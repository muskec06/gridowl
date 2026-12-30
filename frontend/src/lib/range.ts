// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useSearchParams } from "react-router";
import { addDays, isDay, marketToday } from "./day";

/** Market days from..to, both included. */
export interface DayRange {
  from: string;
  to: string;
}

const DEFAULT_DAYS = 7;

export const lastDays = (days: number, today: string): DayRange => ({
  from: addDays(today, 1 - days),
  to: today,
});

export const daysIn = ({ from, to }: DayRange) =>
  Math.round((Date.parse(to) - Date.parse(from)) / 86_400_000) + 1;

/** Hours for a month, then days, then months: a chart never gets more than some 750 points. */
export const stepFor = (range: DayRange) => {
  const days = daysIn(range);
  if (days <= 31) return "hour";
  return days <= 400 ? "day" : "month";
};

/** Range from the address (?from=&to=); the last seven days when absent or impossible. */
export function useDayRange(): [DayRange, (range: DayRange) => void] {
  const [params, setParams] = useSearchParams();
  const from = params.get("from");
  const to = params.get("to");
  const range =
    isDay(from) && isDay(to) && from <= to && daysIn({ from, to }) <= 4000
      ? { from, to }
      : lastDays(DEFAULT_DAYS, marketToday());
  const setRange = (next: DayRange) =>
    setParams(
      (current) => {
        current.set("from", next.from);
        current.set("to", next.to);
        return current;
      },
      { replace: true },
    );
  return [range, setRange];
}
