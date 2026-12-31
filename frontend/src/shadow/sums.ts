// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ShadowDay, ShadowSide } from "@/api/shadow";

export interface ShadowSum {
  days: number;
  hours: number;
  metered: number;
  given: ShadowSide;
  ours: ShadowSide;
  saved: number | null;
  /** Days on which gridowl's offer would have cost less, of those with a price. */
  better: number;
  priced: number;
}

const add = (rows: ShadowSide[]): ShadowSide => ({
  offered_mwh: rows.reduce((sum, row) => sum + row.offered_mwh, 0),
  error_mwh: rows.reduce((sum, row) => sum + row.error_mwh, 0),
  cost: rows.length ? rows.reduce((sum, row) => sum + (row.cost ?? 0), 0) : null,
});

/** Errors over every compared day; money only over the days whose hours all have a price, the
 * same days for both offers. */
export function shadowSum(rows: ShadowDay[]): ShadowSum {
  const days = rows.filter((row) => row.compared > 0);
  const priced = days.filter((row) => row.saved !== null);
  const side = (key: "given_side" | "ours_side") => ({
    ...add(days.map((row) => row[key])),
    cost: add(priced.map((row) => row[key])).cost,
  });
  return {
    days: days.length,
    hours: days.reduce((sum, row) => sum + row.compared, 0),
    metered: days.reduce((sum, row) => sum + row.metered_mwh, 0),
    given: side("given_side"),
    ours: side("ours_side"),
    saved: priced.length ? priced.reduce((sum, row) => sum + row.saved!, 0) : null,
    better: priced.filter((row) => row.saved! > 0).length,
    priced: priced.length,
  };
}

/** The days on which the offers differ most in money, largest first. */
export const mostDifferent = (rows: ShadowDay[], count = 3): ShadowDay[] =>
  rows
    .filter((row) => Math.abs(row.saved ?? 0) >= 0.5)
    .toSorted((a, b) => Math.abs(b.saved!) - Math.abs(a.saved!))
    .slice(0, count);
