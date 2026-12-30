// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
/** Sum of 24 mean powers in MW: the day's energy in MWh, free of rounding dust. */
export const totalOf = (megawatts: number[]) =>
  Math.round(megawatts.reduce((all, mw) => all + mw, 0) * 1000) / 1000 || 0; // never -0

/** Decimals that all the numbers need, at least one and at most three (kW). */
export function decimals(columns: number[][]): number {
  const needs = (digits: number) =>
    columns.flat().some((mw) => Math.abs(mw * 10 ** digits - Math.round(mw * 10 ** digits)) > 1e-6);
  return needs(2) ? 3 : needs(1) ? 2 : 1;
}

/** Periods 1..24 by the hour in which they begin: "09, 10". */
export const hoursOf = (periods: number[]) =>
  periods.map((period) => String(period - 1).padStart(2, "0")).join(", ");
