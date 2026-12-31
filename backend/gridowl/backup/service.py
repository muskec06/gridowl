# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Backups of the database and the trained models, and the way back.

A backup is one sealed file: every table as PostgreSQL's own COPY text, taken in one snapshot, the
model files, and a list of what is in it. The tables themselves come from the migrations, so a
backup can be put into any later version of gridowl and of PostgreSQL."""

import json
import logging
import os
import tarfile
import tempfile
from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from io import BytesIO
from pathlib import Path
from typing import IO, Any, BinaryIO, cast

from alembic.util import CommandError
from sqlalchemy import Connection, Engine, MetaData, Table, text

from gridowl.backup.vault import DamagedError, Opener, Sealer
from gridowl.core.db import make_engine
from gridowl.core.time import MARKET_TZ
from gridowl.migrate import upgrade
from gridowl.settings import Settings

log = logging.getLogger(__name__)
DAILY = time(2, 30)  # local; the first jobs of the day start later
LATE = timedelta(hours=30)
KEEP_DAYS, KEEP_WEEKS, KEEP_MONTHS = 7, 5, 12
_NAME = "gridowl-%Y%m%dT%H%M%SZ.backup"
_REVISION = "alembic_version"
_MANIFEST = "manifest.json"
_TABLES = "tables/"
_MODELS = "models/"


class RefusedError(Exception):
    """The backup cannot be made or put back here; nothing was changed."""


@dataclass(frozen=True)
class Backup:
    path: Path
    at: datetime
    size: int


@dataclass(frozen=True)
class Content:
    revision: str
    tables: dict[str, tuple[list[str], int]]  # columns, rows
    models: int

    @property
    def rows(self) -> int:
        return sum(rows for _, rows in self.tables.values())


class _Lines:
    """Counts the rows of COPY text: one per line, line breaks in values are escaped."""

    def __init__(self, file: IO[bytes]) -> None:
        self._file = file
        self.count = 0

    def write(self, data: bytes) -> int:
        self.count += data.count(b"\n")
        return self._file.write(data)

    def read(self, size: int = -1) -> bytes:
        data = self._file.read(size)
        self.count += data.count(b"\n")
        return data


def possible(settings: Settings) -> bool:
    return settings.backup_dir is not None and settings.database_url.startswith("postgresql")


def listed(settings: Settings) -> list[Backup]:
    """Finished backups, the newest first."""
    folder = settings.backup_dir
    if folder is None or not folder.is_dir():
        return []
    found: list[Backup] = []
    for path in folder.iterdir():
        try:
            at = datetime.strptime(path.name, _NAME).replace(tzinfo=UTC)
        except ValueError:
            continue  # not made here
        found.append(Backup(path, at, path.stat().st_size))
    return sorted(found, key=lambda row: row.at, reverse=True)


def late(settings: Settings, now: datetime) -> bool:
    """No good backup for more than a day, where there should be one."""
    if settings.backup_dir is None and settings.environment != "production":
        return False
    rows = listed(settings)
    return not rows or now - rows[0].at > LATE


def due(settings: Settings, now: datetime) -> bool:
    """Whether last night's backup is still missing."""
    local = now.astimezone(MARKET_TZ)
    planned = datetime.combine(local.date(), DAILY, MARKET_TZ)
    if planned > local:
        planned -= timedelta(days=1)
    rows = listed(settings)
    return not rows or rows[0].at < planned


def _copy(connection: Connection, command: str, stream: object) -> None:
    raw = cast(Any, connection.connection.dbapi_connection)
    raw.cursor().execute(command, stream=stream)


def _tables(connection: Connection) -> list[Table]:
    """In an order in which rows can be put in."""
    meta = MetaData()
    meta.reflect(connection)
    return [table for table in meta.sorted_tables if table.name != _REVISION]


def _target(connection: Connection, table: str, columns: Iterable[str]) -> str:
    quote = connection.dialect.identifier_preparer.quote
    return f"{quote(table)} ({', '.join(map(quote, columns))})"


def _add(tar: tarfile.TarFile, name: str, file: BinaryIO, size: int) -> None:
    entry = tarfile.TarInfo(name)
    entry.size = size
    tar.addfile(entry, file)


def _write(connection: Connection, settings: Settings, folder: Path, out: BinaryIO) -> None:
    sealer = Sealer(out, settings.secret_key)
    with tarfile.open(fileobj=cast(BinaryIO, sealer), mode="w|gz") as tar:
        revision = connection.scalar(text(f"select version_num from {_REVISION}"))
        tables: dict[str, tuple[list[str], int]] = {}
        for table in _tables(connection):
            columns = [column.name for column in table.columns]
            with tempfile.TemporaryFile(dir=folder) as file:
                lines = _Lines(file)
                target = _target(connection, table.name, columns)
                _copy(connection, f"COPY {target} TO STDOUT", lines)
                size = file.tell()
                file.seek(0)
                _add(tar, f"{_TABLES}{table.name}", file, size)
            tables[table.name] = (columns, lines.count)
        models = 0
        root = settings.model_dir
        for path in sorted(root.rglob("*")) if root.is_dir() else []:
            if path.is_file():
                content = path.read_bytes()
                name = _MODELS + path.relative_to(root).as_posix()
                _add(tar, name, BytesIO(content), len(content))
                models += 1
        manifest = {"revision": revision, "tables": tables, "models": models}
        content = json.dumps(manifest).encode()
        _add(tar, _MANIFEST, BytesIO(content), len(content))
    sealer.close()


def create(settings: Settings, now: datetime) -> Backup:
    """Make a backup and read it once before it counts as one."""
    folder = settings.backup_dir
    if folder is None or not possible(settings):
        raise RefusedError("backups need GRIDOWL_BACKUP_DIR and PostgreSQL")
    folder.mkdir(parents=True, exist_ok=True)
    final = folder / now.astimezone(UTC).strftime(_NAME)
    partial = folder / f".{final.name}.part"
    engine = make_engine(settings.database_url)
    try:
        # one snapshot: rows that come while it runs are in the next backup
        with (
            engine.connect().execution_options(isolation_level="REPEATABLE READ") as connection,
            open(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as out,
        ):
            _write(connection, settings, folder, out)
            out.flush()
            os.fsync(out.fileno())
        content = check(settings, partial)
        partial.rename(final)
    finally:
        engine.dispose()
        partial.unlink(missing_ok=True)
    log.info("backup %s: %d rows, %d models", final.name, content.rows, content.models)
    return Backup(final, now, final.stat().st_size)


@contextmanager
def _opened(settings: Settings, path: Path) -> Generator[tarfile.TarFile]:
    with path.open("rb") as file:
        opener = Opener(file, settings.secret_key)
        try:
            with tarfile.open(fileobj=cast(BinaryIO, opener), mode="r|gz") as tar:
                yield tar
            opener.read()  # up to the mark of the end
        except (tarfile.TarError, EOFError) as error:
            raise DamagedError(f"the backup cannot be read: {error}") from None


def _file(tar: tarfile.TarFile, entry: tarfile.TarInfo) -> IO[bytes]:
    file = tar.extractfile(entry)
    if file is None:
        raise DamagedError(f"unexpected entry {entry.name}")
    return file


def check(settings: Settings, path: Path) -> Content:
    """Read the whole file and compare it with its own list."""
    rows: dict[str, int] = {}
    models = 0
    manifest: dict[str, Any] | None = None
    with _opened(settings, path) as tar:
        for entry in tar:
            file = _file(tar, entry)
            if entry.name == _MANIFEST:
                manifest = json.load(file)
                continue
            lines = _Lines(file)
            while lines.read(1 << 20):
                pass
            if entry.name.startswith(_TABLES):
                rows[entry.name.removeprefix(_TABLES)] = lines.count
            else:
                models += 1
    if manifest is None:
        raise DamagedError("the backup has no list of its content")
    tables = {name: (columns, count) for name, (columns, count) in manifest["tables"].items()}
    if models != manifest["models"] or rows != {name: count for name, (_, count) in tables.items()}:
        raise DamagedError("the backup does not hold what its list says")
    return Content(manifest["revision"], tables, models)


def _clear(engine: Engine) -> None:
    """Only a database without a single row is cleared."""
    with engine.begin() as connection:
        tables = _tables(connection)
        quote = connection.dialect.identifier_preparer.quote
        for table in tables:
            if connection.scalar(text(f"select exists (select from {quote(table.name)})")):
                text_ = f"the database is not empty ({table.name}); restore into a new one"
                raise RefusedError(text_)
        everything = MetaData()
        everything.reflect(connection)
        everything.drop_all(connection)


def restore(settings: Settings, path: Path, say: Callable[[str], None] = log.info) -> Content:
    """Put a backup into an empty database, then bring it to this version of gridowl."""
    if not settings.database_url.startswith("postgresql"):
        raise RefusedError("a backup is restored into PostgreSQL")
    content = check(settings, path)
    say(f"backup is whole: {content.rows} rows in {len(content.tables)} tables")
    engine = make_engine(settings.database_url)
    try:
        _clear(engine)
        try:
            upgrade(settings.database_url, content.revision)
        except CommandError:
            raise RefusedError("the backup is from a newer version of gridowl") from None
        with engine.begin() as connection, _opened(settings, path) as tar:
            _fill(connection, tar, content, settings.model_dir)
    finally:
        engine.dispose()
    upgrade(settings.database_url)
    say(f"restored: every row counted, {content.models} model files")
    return content


def _fill(connection: Connection, tar: tarfile.TarFile, content: Content, models: Path) -> None:
    quote = connection.dialect.identifier_preparer.quote
    names = ", ".join(map(quote, content.tables))
    # rows that a migration puts in are in the backup too
    connection.execute(text(f"truncate {names}"))
    for entry in tar:
        name = entry.name
        if name.startswith(_TABLES):
            table = name.removeprefix(_TABLES)
            columns, rows = content.tables[table]
            target = _target(connection, table, columns)
            _copy(connection, f"COPY {target} FROM STDIN", _file(tar, entry))
            found = connection.scalar(text(f"select count(*) from {quote(table)}"))
            if found != rows:
                raise DamagedError(f"{table}: {found} rows instead of {rows}")
            if "id" in columns:
                sequence = connection.scalar(
                    text("select pg_get_serial_sequence(:table, 'id')"), {"table": quote(table)}
                )
                if sequence and rows:
                    connection.execute(
                        text(f"select setval(:name, (select max(id) from {quote(table)}))"),
                        {"name": sequence},
                    )
        elif name.startswith(_MODELS):
            entry.name = name.removeprefix(_MODELS)
            tar.extract(entry, models, filter="data")


def kept(times: Iterable[datetime]) -> set[datetime]:
    """The newest of each of the last days, weeks and months that have one."""
    newest = sorted(times, reverse=True)
    keep: set[datetime] = set()

    def last(count: int, part: Callable[[date], object]) -> None:
        seen: set[object] = set()
        for at in newest:
            label = part(at.astimezone(MARKET_TZ).date())
            if label not in seen and len(seen) < count:
                seen.add(label)
                keep.add(at)

    last(KEEP_DAYS, lambda day: day)
    last(KEEP_WEEKS, lambda day: day.isocalendar()[:2])
    last(KEEP_MONTHS, lambda day: (day.year, day.month))
    return keep


def thin_out(settings: Settings) -> int:
    """Delete backups that are no longer needed; return how many."""
    rows = listed(settings)
    keep = kept(row.at for row in rows)
    old = [row for row in rows if row.at not in keep]
    for row in old:
        row.path.unlink()
    return len(old)
