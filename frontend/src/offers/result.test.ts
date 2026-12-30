// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, test } from "vitest";
import { summarize } from "./result";

const hour = (offered: number | null, lots: number | null, differs = false) => ({
  hour: "2026-03-10T21:00:00Z",
  offered_lots: offered,
  forecast_mwh: null,
  lots,
  price: lots === null ? null : 1000,
  amount: lots === null ? null : lots * 100,
  published_price: null,
  price_differs: differs,
});

test("sums what is known and names the hours to look at", () => {
  const found = summarize([hour(10, 10), hour(10, 7), hour(5, null), hour(null, -3, true)]);
  expect(found).toEqual({ lots: 14, amount: 1400, apart: [2], prices: [4], missing: [3] });
  expect(summarize([])).toMatchObject({ lots: null, amount: null });
});
