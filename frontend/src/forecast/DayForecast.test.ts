// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, it } from "vitest";
import type { ForecastDay } from "@/api/forecast";
import { toRows } from "./DayForecast";

const hour = (n: number, actual_mwh: number | null, provisional = false) => ({
  hour: `2026-03-10T0${n}:00:00Z`,
  actual_mwh,
  provisional,
  temperature: 8,
});

it("compares only hours that were measured", () => {
  const day = {
    can_issue: false,
    issues: 1,
    run: { values: [0, 1, 2].map((n) => ({ hour: hour(n, 0).hour, mwh: 11, uncorrected_mwh: 11 })) },
    hours: [hour(0, 10), hour(1, 10, true), hour(2, null), hour(3, 10)],
  } as unknown as ForecastDay;
  const rows = toRows(day);
  expect(rows.map((row) => row.error)).toEqual([10, null, null, null]);
  expect(rows.map((row) => row.period)).toEqual([1, 2, 3, 4]);
  expect(rows[3]?.forecast).toBeNull();
});
