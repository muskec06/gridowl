// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useSearchParams } from "react-router";
import { MARKET_TZ } from "./format";

/** Today's market day in Türkiye as YYYY-MM-DD, whatever the browser's time zone. */
export function marketToday(now: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: MARKET_TZ }).format(now);
}

export function addDays(day: string, days: number): string {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

export function isDay(value: string | null): value is string {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().startsWith(value);
}

/** Delivery day from the address (?day=); tomorrow when absent, so links stay shareable. */
export function useDeliveryDay(): [string, (day: string) => void] {
  const [params, setParams] = useSearchParams();
  const fromUrl = params.get("day");
  const day = isDay(fromUrl) ? fromUrl : addDays(marketToday(), 1);
  const setDay = (next: string) => {
    setParams(
      (current) => {
        current.set("day", next);
        return current;
      },
      { replace: true },
    );
  };
  return [day, setDay];
}
