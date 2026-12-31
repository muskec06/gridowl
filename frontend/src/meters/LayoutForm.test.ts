// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { describe, expect, it } from "vitest";
import { spanText } from "./FileTable";
import { toLayout } from "./LayoutForm";

const ROWS = [["Rapor"], ["Tarih", "Saat", "Tüketim", ""], ["10.03.2026", "00:00", "5", "9"]];
const DRAFT = {
  sheet: "Veri",
  header_row: 2,
  date: 0,
  time: 1,
  consumption: 2,
  generation: null,
  meter: null,
  meter_from: "column" as const,
  unit: "kWh" as const,
  minutes: 60 as const,
  clock: "start" as const,
  zero_missing: false,
};

describe("the layout a person describes", () => {
  it("knows columns by their headings", () => {
    const layout = toLayout(DRAFT, ROWS, 1);
    expect(layout?.time).toEqual({ index: 1, name: "Saat" });
    expect(layout?.sheet).toBeNull();
    expect(layout?.meter_from).toBe("choice");
    expect(toLayout(DRAFT, ROWS, 2)?.sheet).toBe("Veri");
  });

  it("is nothing while something is missing", () => {
    expect(toLayout({ ...DRAFT, time: null }, ROWS, 1)).toBeNull();
    expect(toLayout({ ...DRAFT, consumption: null }, ROWS, 1)).toBeNull();
    expect(toLayout({ ...DRAFT, generation: 3 }, ROWS, 1)).toBeNull(); // no heading
    expect(toLayout({ ...DRAFT, header_row: 1 }, ROWS, 1)).toBeNull();
    expect(toLayout({ ...DRAFT, date: null, clock: "number" }, ROWS, 1)).toBeNull();
  });
});

it("names a whole month and the days of anything else", () => {
  expect(spanText("2026-02-01", "2026-02-28", "tr")).toBe("Şubat 2026");
  expect(spanText("2026-02-01", "2026-02-03", "tr")).toBe("01.02.2026 – 03.02.2026");
  expect(spanText("2026-02-03", "2026-02-03", "tr")).toBe("03.02.2026");
  expect(spanText(null, null, "tr")).toBeNull();
});
