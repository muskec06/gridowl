// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { describe, expect, it } from "vitest";
import type { ImbalanceDay } from "@/api/imbalance";
import { settledDay, share, sumOf } from "./sums";

const DAY: ImbalanceDay = {
  day: "2026-03-10",
  from_offers: false,
  lacking: [],
  hours: 24,
  approved_hours: 0,
  provisional: false,
  metered_mwh: 200,
  surplus_mwh: 4,
  shortage_mwh: 6,
  amount: -9000,
  cost: 2500,
};

describe("imbalance sums", () => {
  it("adds the days up", () => {
    const sum = sumOf([DAY, { ...DAY, metered_mwh: 100, surplus_mwh: 0, shortage_mwh: 5 }]);
    expect(sum).toEqual({
      hours: 48,
      metered: 300,
      shortage: 11,
      surplus: 4,
      amount: -18000,
      cost: 5000,
    });
    expect(share(sum)).toBe(5);
    expect(share(sumOf([]))).toBeNull();
  });

  it("shows yesterday while a day ahead is picked", () => {
    expect(settledDay("2026-03-12", "2026-03-11", "2026-03-10")).toBe("2026-03-10");
    expect(settledDay("2026-03-11", "2026-03-11", "2026-03-10")).toBe("2026-03-11");
    expect(settledDay("2026-02-01", "2026-03-11", "2026-03-10")).toBe("2026-02-01");
  });
});
