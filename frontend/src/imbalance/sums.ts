// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ImbalanceDay } from "@/api/imbalance";

export interface Sum {
  hours: number;
  metered: number;
  shortage: number;
  surplus: number;
  amount: number;
  cost: number;
}

export function sumOf(days: ImbalanceDay[]): Sum {
  const add = (value: (day: ImbalanceDay) => number) =>
    days.reduce((sum, day) => sum + value(day), 0);
  return {
    hours: add((day) => day.hours),
    metered: add((day) => day.metered_mwh),
    shortage: add((day) => day.shortage_mwh),
    surplus: add((day) => day.surplus_mwh),
    amount: add((day) => day.amount),
    cost: add((day) => day.cost),
  };
}

/** Imbalance in percent of the measured energy; null without any. */
export const share = (sum: Sum): number | null =>
  sum.metered > 0 ? ((sum.shortage + sum.surplus) / sum.metered) * 100 : null;

/** The delivery day stands ahead mostly; the newest day with readings is yesterday. */
export const settledDay = (day: string, today: string, yesterday: string): string =>
  day > today ? yesterday : day;
