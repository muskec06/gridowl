// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { addDays, isDay } from "./day";

/** What a person types as a day → YYYY-MM-DD: 3.1.2027, 03/01/2027, 03012027 or 2027-01-03. The
 * day always comes before the month. Null while it is no day, or one nobody can mean. */
export function parseDay(text: string): string | null {
  const typed = text.trim();
  const parts =
    /^(\d{1,2})[./ -](\d{1,2})[./ -](\d{4})$/.exec(typed) ?? /^(\d{2})(\d{2})(\d{4})$/.exec(typed);
  const day = parts
    ? `${parts[3]}-${parts[2]!.padStart(2, "0")}-${parts[1]!.padStart(2, "0")}`
    : typed;
  return isDay(day) && day >= "2000" ? day : null;
}

/** 9:30, 09.30 or 0930 → 09:30; null when it is no time. */
export function parseClock(text: string): string | null {
  const parts = /^(\d{1,2})[:.](\d{2})$/.exec(text.trim()) ?? /^(\d{2})(\d{2})$/.exec(text.trim());
  if (!parts || Number(parts[1]) > 23 || Number(parts[2]) > 59) return null;
  return `${parts[1]!.padStart(2, "0")}:${parts[2]}`;
}

export function addMonths(day: string, months: number): string {
  const [year, month, date] = day.split("-").map(Number) as [number, number, number];
  const last = new Date(Date.UTC(year, month + months, 0)).getUTCDate();
  return new Date(Date.UTC(year, month - 1 + months, Math.min(date, last)))
    .toISOString()
    .slice(0, 10);
}

/** 0 for Monday. */
export const weekday = (day: string) => (new Date(`${day}T00:00:00Z`).getUTCDay() + 6) % 7;

/** The whole weeks, Monday first, that a month touches. */
export function monthGrid(day: string): string[] {
  const first = `${day.slice(0, 8)}01`;
  const last = addDays(addMonths(first, 1), -1);
  const start = addDays(first, -weekday(first));
  const end = addDays(last, 6 - weekday(last));
  const days = [start];
  while (days.at(-1)! < end) days.push(addDays(days.at(-1)!, 1));
  return days;
}

/** Where a key leads in the calendar; null for the other keys. */
export function step(key: string, day: string): string | null {
  switch (key) {
    case "ArrowLeft":
      return addDays(day, -1);
    case "ArrowRight":
      return addDays(day, 1);
    case "ArrowUp":
      return addDays(day, -7);
    case "ArrowDown":
      return addDays(day, 7);
    case "Home":
      return addDays(day, -weekday(day));
    case "End":
      return addDays(day, 6 - weekday(day));
    case "PageUp":
      return addMonths(day, -1);
    case "PageDown":
      return addMonths(day, 1);
    default:
      return null;
  }
}
