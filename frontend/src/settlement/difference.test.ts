// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, test } from "vitest";
import type { MeterMonth } from "@/api/settlement";
import { difference, openHours, percent, totals } from "./difference";

const ROW: MeterMonth = {
  code: "M",
  meter_id: 1,
  name: "Demo",
  kind: "consumption",
  state: "differs",
  own_mwh: 200,
  approved_mwh: 201,
  settled_mwh: 203,
  previous_mwh: null,
  hours_apart: 1,
  hours_not_approved: 2,
  hours_not_read: 3,
  hours_filled: 4,
};

test("a difference needs both values", () => {
  expect(difference(200, 201)).toBe(1);
  expect(difference(null, 201)).toBeNull();
  expect(difference(200, null)).toBeNull();
});

test("the percentage is of the own value", () => {
  expect(percent(200, 201)).toBeCloseTo(0.5);
  expect(percent(0, 1)).toBeNull();
});

test("stand-ins are not a difference by themselves", () => {
  expect(openHours(ROW)).toBe(6);
});

test("a meter with one value stays out of the totals", () => {
  const rows = [ROW, { ...ROW, own_mwh: 50, approved_mwh: null }, { ...ROW, own_mwh: null }];
  expect(totals(rows)).toEqual({ own: 200, approved: 201, meters: 1 });
});
