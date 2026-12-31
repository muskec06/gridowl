# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Workbooks as portals write them, all made up here."""

import io
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import pytest
from openpyxl import Workbook

from gridowl.connectors import meter_layout
from gridowl.connectors.meter_excel import FileProblem
from gridowl.connectors.meter_layout import Clock, Column, Layout, MeterFrom

MIDNIGHT = datetime(2026, 3, 9, 21, tzinfo=UTC)  # 2026-03-10 in Türkiye
HOUR = timedelta(hours=1)


def _excel(hour: int, minute: int = 0, second: int = 0) -> datetime:
    """A cell with day and time: Excel knows no time zone."""
    return datetime.combine(date(2026, 3, 10), time(hour, minute, second))


def workbook(*rows: Sequence[Any], sheet: str = "Sayfa1") -> bytes:
    book = Workbook()
    page = book.active
    assert page is not None
    page.title = sheet
    for row in rows:
        page.append(list(row))
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _layout(header: Sequence[str], **given: Any) -> Layout:
    """Columns by heading."""
    fields = ("date", "time", "consumption", "generation", "meter")
    columns = {
        name: Column(index=header.index(given.pop(name)), name=header[header.index(value)])
        for name, value in list(given.items())
        if name in fields
    }
    start: dict[str, Any] = {
        "header_row": 1,
        "meter_from": MeterFrom.CHOICE,
        "unit": "kWh",
        "minutes": 60,
        "clock": Clock.START,
    }
    return Layout.model_validate(start | given | columns)


def _read(content: bytes, layout: Layout) -> list[tuple[int, float | None, float | None]]:
    """Hours after midnight with their values, of a file with one meter."""
    [part] = meter_layout.read(meter_layout.open_book(content), layout)
    return [((h.hour - MIDNIGHT) // HOUR, h.consumption, h.generation) for h in part.hours]


@pytest.mark.parametrize(
    ("cells", "clock"),
    [
        (["10.03.2026 00:00", "10.03.2026 01:00"], Clock.START),
        (["10/03/2026 01:00:00", "10/03/2026 02:00:00"], Clock.END),
        (["2026-03-10T00:00", "2026-03-10T01:00"], Clock.START),
        ([_excel(1), _excel(1, 59, 59)], Clock.END),
        (["10.03.2026 00:00 - 01:00", "10.03.2026 01:00 - 02:00"], Clock.END),
    ],
)
def test_day_and_time_in_one_column(cells: list[Any], clock: Clock) -> None:
    header = ["Tarih", "Tüketim (kWh)"]
    content = workbook(header, [cells[0], 5], [cells[1], "1.234,5"])
    layout = _layout(header, time="Tarih", consumption="Tüketim (kWh)", clock=clock)
    assert _read(content, layout) == [(0, 5, None), (1, 1234.5, None)]


@pytest.mark.parametrize(
    ("cells", "clock"),
    [
        (["00:00", "23:00"], Clock.START),
        (["01:00", "24:00"], Clock.END),
        ([time(0), time(23)], Clock.START),
        (["00-01", "23-24"], Clock.END),
        ([0, 23], Clock.START),
        ([1, 24], Clock.NUMBER),
        (["1", "24"], Clock.NUMBER),
    ],
)
def test_day_and_time_in_two_columns(cells: list[Any], clock: Clock) -> None:
    header = ["Tarih", "Saat", "Veriş"]
    content = workbook(header, [date(2026, 3, 10), cells[0], 2], ["10.03.2026", cells[1], 3])
    layout = _layout(header, date="Tarih", time="Saat", generation="Veriş", clock=clock, unit="MWh")
    assert _read(content, layout) == [(0, None, 2000), (23, None, 3000)]


def test_midnight_as_an_end_belongs_to_the_day_before() -> None:
    header = ["Zaman", "Tüketim"]
    content = workbook(header, ["10.03.2026 23:00", 1], ["11.03.2026 00:00", 2])
    layout = _layout(header, time="Zaman", consumption="Tüketim", clock=Clock.END)
    assert _read(content, layout) == [(22, 1, None), (23, 2, None)]


def test_quarters_become_hours_only_when_all_are_there() -> None:
    header = ["Tarih", "Saat", "Çekiş", "Veriş"]
    rows: list[list[Any]] = [
        ["10.03.2026", f"{q // 4:02d}:{q % 4 * 15:02d}", 1 + q % 4, 0.5]
        for q in range(12)
        if q != 6  # 01:30 lacks
    ]
    rows[-1][2:] = [None, None]  # 02:45 is there without values
    layout = _layout(
        header, date="Tarih", time="Saat", consumption="Çekiş", generation="Veriş", minutes=15
    )
    [part] = meter_layout.read(meter_layout.open_book(workbook(header, *rows)), layout)
    assert [(h.consumption, h.generation) for h in part.hours] == [(10, 2)]
    assert part.incomplete == 2


def test_meters_in_a_column_and_a_total_below() -> None:
    header = ["Tesisat No", "Tarih", "Tüketim"]
    content = workbook(
        ["Rapor"],
        header,
        [111.0, "10.03.2026 00:00", 1],
        [222, "10.03.2026 00:00", 2],
        ["Toplam", None, 3],
    )
    layout = _layout(
        header,
        time="Tarih",
        consumption="Tüketim",
        meter="Tesisat No",
        meter_from=MeterFrom.COLUMN,
        header_row=2,
    )
    parts = meter_layout.read(meter_layout.open_book(content), layout)
    assert [(p.meter, p.hours[0].consumption) for p in parts] == [("111", 1), ("222", 2)]


@pytest.mark.parametrize(
    ("row", "code"),
    [
        (["31.02.2026 00:00", 1], "bad_day"),
        (["10.03.2026 25:00", 1], "bad_time"),
        (["10.03.2026 00:15", 1], "bad_time"),  # not a file of whole hours
        (["10.03.2026 01:00", "x"], "bad_value"),
        (["10.03.2026 01:00", -1], "bad_value"),
        (["10.03.2026 00:00", 1], "repeated_hour"),
    ],
)
def test_what_is_wrong_and_where(row: list[Any], code: str) -> None:
    header = ["Tarih", "Tüketim"]
    content = workbook(header, ["10.03.2026 00:00", 1], row)
    with pytest.raises(FileProblem) as caught:
        _read(content, _layout(header, time="Tarih", consumption="Tüketim"))
    assert (caught.value.code, caught.value.row) == (code, 3)


def test_a_file_is_recognized_by_its_headings() -> None:
    layout = _layout(["Tarih", "Tüketim"], time="Tarih", consumption="Tüketim")

    def fits(*header: str) -> bool:
        return meter_layout.fits(meter_layout.open_book(workbook(header)), layout)

    assert fits("TARİH", "tüketim ")
    assert fits("No", "Tarih", "Tüketim")  # a column was put in front
    assert not fits("Tarih", "Üretim")
    assert not fits("No", "Tarih", "Tüketim", "Tüketim")
    moved = workbook(["No", "Tarih", "Tüketim"], [7, "10.03.2026 00:00", 5])
    assert _read(moved, layout) == [(0, 5, None)]


def test_the_guess() -> None:
    content = workbook(
        ["Saatlik Rapor"],
        [],
        ["Sayaç No", "Tarih", "Saat", "Reaktif", "Aktif Tüketim (MWh)", "Aktif Üretim (MWh)"],
        ["111", "10.03.2026", "00:15", 9, 1, 0],
        ["111", "10.03.2026", "00:30", 9, 1, 0],
        sheet="Veri",
    )
    draft = meter_layout.guess(meter_layout.open_book(content), "a.xlsx", {"111"})
    assert (draft.sheet, draft.header_row, draft.unit, draft.minutes) == ("Veri", 3, "MWh", 15)
    assert (draft.meter, draft.date, draft.time) == (0, 1, 2)
    assert (draft.consumption, draft.generation) == (4, 5)
    assert (draft.clock, draft.meter_from) == (Clock.END, MeterFrom.COLUMN)
    numbered = workbook(["Tarih", "Saat", "Tüketim"], *[["10.03.2026", n, 1] for n in range(1, 25)])
    draft = meter_layout.guess(meter_layout.open_book(numbered), "a.xlsx", set())
    assert (draft.clock, draft.minutes, draft.meter_from) == (Clock.NUMBER, 60, MeterFrom.CHOICE)
    together = workbook(["Tarih/Saat", "Tüketim"], ["10.03.2026 00:00", 1])
    draft = meter_layout.guess(meter_layout.open_book(together), "a.xlsx", set())
    assert (draft.date, draft.time, draft.clock) == (None, 0, Clock.START)
    nothing = meter_layout.guess(meter_layout.open_book(workbook(["a"], ["b"])), "a.xlsx", set())
    assert nothing.time is None
