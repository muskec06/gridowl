// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { MeterMonth } from "@/api/settlement";

/** Approved minus own; null when one of them is missing. */
export function difference(own: number | null, approved: number | null): number | null {
  return own === null || approved === null ? null : approved - own;
}

/** Share of the own value in percent. */
export function percent(own: number | null, approved: number | null): number | null {
  const gap = difference(own, approved);
  return gap === null || !own ? null : (gap / own) * 100;
}

/** Hours of which something is to be said. */
export const openHours = (row: MeterMonth): number =>
  row.hours_apart + row.hours_not_approved + row.hours_not_read;

/** Sums over the meters that have both values, so that the two can be compared. */
export function totals(rows: MeterMonth[]): { own: number; approved: number; meters: number } {
  const both = rows.filter((row) => row.own_mwh !== null && row.approved_mwh !== null);
  return {
    own: both.reduce((sum, row) => sum + row.own_mwh!, 0),
    approved: both.reduce((sum, row) => sum + row.approved_mwh!, 0),
    meters: both.length,
  };
}
