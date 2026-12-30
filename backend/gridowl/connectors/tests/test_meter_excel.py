# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from openpyxl import Workbook

from gridowl.connectors.meter_excel import (
    ExcelHour,
    FileName,
    FileProblem,
    arrived,
    parse,
    parse_name,
)

NAME = FileName(2026, 2, "9001")
HEADER = ["Time", "Date", "Consumption", "Generation"]


def _book(*rows: list[object]) -> bytes:
    book = Workbook()
    assert book.active is not None
    for row in rows:
        book.active.append(row)
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("text", "month"),
    [
        ("OSF_February_2026_9001.xlsx", 2),
        ("OSF_Şubat_2026_9001.xlsx", 2),
        ("OSF_ŞUBAT_2026_9001.XLSX", 2),
        ("osf_subat_2026_9001 (1).xlsx", 2),
        ("OSF_KASIM_2026_9001.xlsx", 11),
        ("OSF_Ağustos_2026_9001.xlsx", 8),
    ],
)
def test_file_names(text: str, month: int) -> None:
    assert parse_name(text) == FileName(2026, month, "9001")


@pytest.mark.parametrize("text", ["readings.xlsx", "OSF_Foo_2026_1.xlsx", "OSF_May_2026_1.csv"])
def test_other_file_names_are_refused(text: str) -> None:
    with pytest.raises(FileProblem, match="file_name"):
        parse_name(text)


def test_turkish_headers_and_numbers() -> None:
    [first, last] = parse(
        _book(["Saat", "Tarih", "Tüketim"], ["23-00", 1, "1.234,5"], ["00-01", "1", 7]), NAME
    )
    assert first == ExcelHour(datetime(2026, 1, 31, 21, tzinfo=UTC), 7, 0)
    assert last == ExcelHour(datetime(2026, 2, 1, 20, tzinfo=UTC), 1234.5, 0)


@pytest.mark.parametrize(
    ("rows", "code", "row"),
    [
        ([["Time", "Date"]], "missing_columns", None),
        ([HEADER], "no_rows", None),
        ([HEADER, ["00-01", 29, 1, 0]], "bad_day", 2),
        ([HEADER, ["24-25", 1, 1, 0]], "bad_time", 2),
        ([HEADER, ["00-01", 1, "x", 0]], "bad_value", 2),
        ([HEADER, ["00-01", 1, -5, 0]], "bad_value", 2),
        ([HEADER, ["00-01", 1, 1, 0], ["00-01", 1, 1, 0]], "repeated_hour", 3),
    ],
)
def test_problems_name_the_row(rows: list[list[object]], code: str, row: int | None) -> None:
    with pytest.raises(FileProblem) as caught:
        parse(_book(*rows), NAME)
    assert (caught.value.code, caught.value.row) == (code, row)


def test_a_broken_file_is_not_a_workbook() -> None:
    with pytest.raises(FileProblem, match="not_a_workbook"):
        parse(b"no zip", NAME)


def _hours(*values: float) -> list[ExcelHour]:
    start = datetime(2026, 2, 1, tzinfo=UTC)
    return [ExcelHour(start + timedelta(hours=i), v, 0) for i, v in enumerate(values)]


def test_which_zeros_have_arrived() -> None:
    def kept(own: list[ExcelHour], *others: list[ExcelHour]) -> list[float]:
        return [h.consumption_kwh for h in arrived(own, others)]

    assert kept(_hours(5, 0, 6, 0, 0)) == [5, 0, 6]  # alone: only the end is unknown
    assert kept(_hours(5, 0, 6, 0), _hours(1, 1, 1, 1)) == [5, 6]
    assert kept(_hours(5, 0, 6, 0), _hours(1, 0, 1, 1)) == [5, 0, 6]  # all closed: a real 0
    assert kept(_hours(0, 0), _hours(1, 1)) == []
