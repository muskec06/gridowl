// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Locale } from "@/preferences";

export const MARKET_TZ = "Europe/Istanbul";
const TAG: Record<Locale, string> = { tr: "tr-TR", en: "en-GB" };

/** 1234.56 → "1.234,56" (tr) or "1,234.56" (en). A missing value is an en dash. */
export function formatNumber(value: number | null | undefined, locale: Locale, digits = 2): string {
  if (value == null || !Number.isFinite(value)) return "–";
  return new Intl.NumberFormat(TAG[locale], {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

/** Instant (ISO, UTC) → date and time in Türkiye. */
export function formatDateTime(iso: string, locale: Locale): string {
  return new Intl.DateTimeFormat(TAG[locale], {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: MARKET_TZ,
  }).format(new Date(iso));
}

/** Day and time without the year, for places with little room. */
export function formatMoment(iso: string, locale: Locale): string {
  return new Intl.DateTimeFormat(TAG[locale], {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: MARKET_TZ,
  }).format(new Date(iso));
}

/** Calendar day (YYYY-MM-DD) → "31.12.2026". */
export function formatDate(day: string, locale: Locale): string {
  return new Intl.DateTimeFormat(TAG[locale], {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${day}T00:00:00Z`));
}

/** Calendar day (YYYY-MM-DD) → "31 Ara". */
export function formatDayMonth(day: string, locale: Locale): string {
  return new Intl.DateTimeFormat(TAG[locale], {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  }).format(new Date(`${day}T00:00:00Z`));
}

/** Calendar day (YYYY-MM-DD, no time zone) → "31 Aralık 2026 Perşembe". */
export function formatDay(day: string, locale: Locale): string {
  return new Intl.DateTimeFormat(TAG[locale], {
    day: "numeric",
    month: "long",
    year: "numeric",
    weekday: "long",
    timeZone: "UTC",
  }).format(new Date(`${day}T00:00:00Z`));
}

/** Calendar day (YYYY-MM-DD) → "Per". */
export function formatWeekday(day: string, locale: Locale): string {
  return new Intl.DateTimeFormat(TAG[locale], { weekday: "short", timeZone: "UTC" }).format(
    new Date(`${day}T00:00:00Z`),
  );
}

/** 2026, 2 → "Şubat 2026". */
export function formatMonth(year: number, month: number, locale: Locale): string {
  return new Intl.DateTimeFormat(TAG[locale], {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year, month - 1, 1)));
}

const hour = (h: number) => `${String(h).padStart(2, "0")}:00`;

/** Period 1 → "00:00–01:00". */
export function formatPeriod(period: number): string {
  return `${hour(period - 1)}–${hour(period)}`;
}
