// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { api, download } from "./client";
import type { Direction } from "./masterData";

export interface UnitMonth {
  name: string;
  direction: Direction;
  /** With energy; so many of the expected ones. */
  hours: number;
  hours_expected: number;
  metered_mwh: number | null;
  /** Approved offers. */
  offered_mwh: number | null;
  offered_days: number;
  forecast_mape: number | null;
  forecast_bias: number | null;
}

/** Over the hours that have an amount. Money, TRY: to receive is positive. */
export interface Totals {
  hours: number;
  bought_mwh: number;
  sold_mwh: number;
  trade_amount: number;
  /** Supply positive, withdrawal negative. */
  metered_mwh: number;
  shortage_mwh: number;
  surplus_mwh: number;
  imbalance_amount: number;
  result: number;
}

export type Reason =
  | "running"
  | "no_position"
  | "from_offers"
  | "no_reading"
  | "no_price"
  | "filled"
  | "provisional_price"
  | "not_approved";

/** Settled less computed imbalance amount, by what made it. */
export interface Parts {
  trade: number;
  metered: number;
  other: number;
  price: number;
  hours: number;
}

export interface MonthReport {
  /** So far. */
  hours_expected: number;
  units: UnitMonth[];
  totals: Totals;
  cost: number;
  /** Why the numbers may still change or are not whole: hours, or days for "running". */
  reasons: Partial<Record<Reason, number>>;
  settled: { version: string; published_at: string; totals: Totals; parts: Parts } | null;
  /** The charge for leaving the schedule, not in the totals; null when no unit pays it. */
  deviation: {
    hours: number;
    hours_expected: number;
    outside_hours: number;
    outside_mwh: number;
    /** Null while a price is missing. */
    amount: number | null;
    /** What the invoices of the month say. */
    invoiced: number | null;
  } | null;
}

const address = (partyId: number, period: string) => `party_id=${partyId}&period=${period}`;

export const useMonthReport = (partyId: number, period: string) =>
  useQuery({
    queryKey: ["report", partyId, period],
    queryFn: () => api<MonthReport>(`/settlement/report?${address(partyId, period)}`),
    placeholderData: keepPreviousData,
  });

export const useReportFile = () =>
  useMutation({
    mutationFn: ({ partyId, period }: { partyId: number; period: string }) =>
      download(`/settlement/report/file?${address(partyId, period)}`, `report_${period}.xlsx`),
  });
