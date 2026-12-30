// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "./client";

/** What the whole system lacked or had too much of. */
export type SystemDirection = "deficit" | "balanced" | "surplus";

/** null: not published yet. */
export interface MarketHour {
  hour: string;
  ptf: number | null;
  /** false: published, but still open to objections. */
  ptf_final: boolean;
  smf: number | null;
  direction: SystemDirection | null;
  /** SMF as TPYS says it, where a connection reads it. */
  operator_smf: number | null;
  /** TPYS has another price or direction than the published one. */
  operator_differs: boolean;
}

/** Over the hours whose value is out. */
export interface Mean {
  value: number | null;
  hours: number;
}

export interface MarketDay {
  hours: MarketHour[];
  ptf_month: Mean;
  smf_month: Mean;
}

export const useMarketDay = (day: string) =>
  useQuery({
    queryKey: ["market", day],
    queryFn: () => api<MarketDay>(`/market?day=${day}`),
    placeholderData: keepPreviousData,
    refetchInterval: 60_000, // SMF comes hour by hour
  });

export interface Income {
  /** TRY; null when no hour has both a reading and a price. */
  income: number | null;
  mwh: number | null;
  mean_ptf: number | null;
  hours: number;
  stand_ins: boolean;
}

/** A plant's energy of a day at the day-ahead price. */
export const useIncome = (plantId: number, day: string) =>
  useQuery({
    queryKey: ["market", "income", plantId, day],
    queryFn: () => api<Income>(`/plants/${plantId}/income?day=${day}`),
    placeholderData: keepPreviousData,
    refetchInterval: 60_000,
  });
