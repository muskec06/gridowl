// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, test } from "vitest";
import type { ShadowDay } from "@/api/shadow";
import { mostDifferent, shadowSum } from "./sums";

const day = (n: number, given: number | null, ours: number | null, compared = 24): ShadowDay => ({
  day: `2026-03-0${n}`,
  source: "forecast",
  given: true,
  compared,
  metered_mwh: compared ? 10 : 0,
  provisional: false,
  given_side: { offered_mwh: 12, error_mwh: 2, cost: given },
  ours_side: { offered_mwh: 11, error_mwh: 1, cost: ours },
  saved: compared && given !== null && ours !== null ? given - ours : null,
  hours: [],
});

test("money counts the same days for both offers", () => {
  const sum = shadowSum([day(1, 100, 40), day(2, 30, 50), day(3, 70, null), day(4, 0, 0, 0)]);
  expect(sum).toMatchObject({ days: 3, hours: 72, metered: 30, saved: 40, better: 1, priced: 2 });
  expect(sum.given).toEqual({ offered_mwh: 36, error_mwh: 6, cost: 130 });
  expect(sum.ours.cost).toBe(90);
  expect(shadowSum([]).saved).toBeNull();
});

test("the days that differ most, in either way", () => {
  const rows = [day(1, 100, 40), day(2, 30, 130), day(3, 5, 5), day(4, 9, 1)];
  expect(mostDifferent(rows, 2).map((row) => row.day)).toEqual(["2026-03-02", "2026-03-01"]);
  expect(mostDifferent(rows)).toHaveLength(3);
});
