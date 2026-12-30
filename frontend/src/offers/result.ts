// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { MarketResult } from "@/api/marketOffer";

type Hour = MarketResult["hours"][number];

const total = (values: (number | null)[]) => {
  const known = values.filter((value) => value !== null);
  return known.length ? known.reduce((sum, value) => sum + value, 0) : null;
};

/** The day in a few figures, and the periods (from 1) that need a look. */
export function summarize(hours: Hour[]) {
  const periods = (test: (hour: Hour) => boolean) =>
    hours.flatMap((hour, i) => (test(hour) ? [i + 1] : []));
  return {
    lots: total(hours.map((hour) => hour.lots)),
    amount: total(hours.map((hour) => hour.amount)),
    /** Matched quantity is not what was offered. */
    apart: periods(
      ({ lots, offered_lots }) => lots !== null && offered_lots !== null && lots !== offered_lots,
    ),
    /** The two published prices are not the same. */
    prices: periods((hour) => hour.price_differs),
    missing: periods((hour) => hour.lots === null),
  };
}
