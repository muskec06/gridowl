# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Excel files from the tables of the user interface."""

import io
import unicodedata
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, Response
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from pydantic import BaseModel, Field

router = APIRouter(tags=["core"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

Cell = str | float | bool | None


class TableIn(BaseModel):
    title: str = Field(max_length=100)
    columns: list[Annotated[str, Field(max_length=200)]] = Field(min_length=1, max_length=200)
    rows: list[list[Cell]] = Field(max_length=100_000)


@dataclass(frozen=True)
class Sheet:
    title: str
    columns: list[str]
    rows: list[list[Cell]]


def _add(book: Workbook, data: Sheet) -> None:
    title = "".join(c for c in data.title if c not in r"[]:*?/\\")[:31] or "Sheet"
    sheet = book.create_sheet(title)
    sheet.freeze_panes = "A2"
    for number, column in enumerate(data.columns, start=1):
        longest = max([len(column), *(len(str(row[number - 1])) for row in data.rows[:200])])
        sheet.column_dimensions[get_column_letter(number)].width = min(longest + 3, 60)

    def cell(value: Cell, bold: bool = False) -> Any:
        made: Any = WriteOnlyCell(sheet, value=value)
        if isinstance(value, str):
            made.data_type = "s"
        if bold:
            made.font = Font(bold=True)
        return made

    sheet.append([cell(column, bold=True) for column in data.columns])
    for row in data.rows:
        sheet.append([cell(value) for value in row])


def sheets(*data: Sheet) -> bytes:
    """Sheets with a bold, frozen header. Text is written as text, never as a formula."""
    book = Workbook(write_only=True)
    for one in data:
        _add(book, one)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def workbook(title: str, columns: list[str], rows: list[list[Cell]]) -> bytes:
    return sheets(Sheet(title, columns, rows))


@router.post("/export/xlsx")
def export_xlsx(table: TableIn) -> Response:
    width = len(table.columns)
    rows = [(row + [None] * width)[:width] for row in table.rows]
    return Response(workbook(table.title, table.columns, rows), media_type=XLSX)


def plain_name(name: str) -> str:
    """A name for a file in letters every system can store."""
    ascii_name = (
        unicodedata.normalize("NFKD", name.replace("ı", "i")).encode("ascii", "ignore").decode()
    )
    return "-".join("".join(c if c.isalnum() else " " for c in ascii_name).split())
