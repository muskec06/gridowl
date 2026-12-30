// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, it } from "vitest";
import { monthEnd, monthsBack } from "./months";

it("goes back over the year", () => {
  expect(monthsBack("2027-02-14", 4)).toEqual([
    "2027-02-01",
    "2027-01-01",
    "2026-12-01",
    "2026-11-01",
  ]);
});

it("ends a month", () => {
  expect(monthEnd("2028-02-01")).toBe("2028-02-29");
  expect(monthEnd("2026-12-01")).toBe("2026-12-31");
});
