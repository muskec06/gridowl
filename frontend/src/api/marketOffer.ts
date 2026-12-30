// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

/** Any unit of the participant; the offer at the market is one for all of them. */
export interface UnitDayKey {
  settlement_unit_id: number;
  day: string;
}

export interface Sending {
  state: "sending" | "unknown" | "confirmed" | "different" | "failed";
  started_at: string;
  started_by: string | null;
  checked_at: string | null;
  /** Null: found at the market, not sent from here. */
  transaction: string | null;
  offer_ids: number[];
  /** Per hour; purchase positive, sale negative. */
  lots: number[];
  market_version: number | null;
  error: string | null;
  message: string | null;
}

export interface MarketStatus {
  participant: string;
  /** Null: the participant has no connection to the market. */
  mode: "prepare" | "approve" | "auto" | null;
  last: Sending | null;
}

export interface Preview {
  participant: string;
  parts: {
    offer_id: number;
    unit: string;
    version: number;
    approved_by: string | null;
    lots: number;
  }[];
  /** Units without an approved offer. */
  lacking: string[];
  lots: number[];
  min_price: number | null;
  max_price: number | null;
  market_min_price: number;
  market_max_price: number;
  buy_limit: number | null;
  sell_limit: number | null;
  held: { version: number; changed_at: string | null; lots: (number | null)[] } | null;
  problems: string[];
}

export interface MarketResult {
  participant: string;
  connected: boolean;
  /** Empty while nothing was fetched. */
  hours: {
    hour: string;
    offered_lots: number | null;
    forecast_mwh: number | null;
    lots: number | null;
    price: number | null;
    /** TRY; to pay is positive, to receive negative. */
    amount: number | null;
    published_price: number | null;
    price_differs: boolean;
  }[];
}

const KEY = "offers"; // with the offers, so that an approval refreshes both
const address = ({ settlement_unit_id, day }: UnitDayKey) =>
  `settlement_unit_id=${settlement_unit_id}&day=${day}`;

export const useMarketStatus = (at: UnitDayKey) =>
  useQuery({
    queryKey: [KEY, "market", at],
    queryFn: () => api<MarketStatus>(`/market-offer?${address(at)}`),
    refetchInterval: (query) => (query.state.data?.last?.state === "sending" ? 5_000 : 60_000),
  });

/** Asks the market itself, each time the dialog opens. */
export const usePreview = (at: UnitDayKey) =>
  useQuery({
    queryKey: ["market-preview", at],
    queryFn: () => api<Preview>(`/market-offer/preview?${address(at)}`),
    staleTime: 0,
    gcTime: 0,
    retry: false,
    refetchOnWindowFocus: false,
  });

function useMarketAction<T>(path: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: T) =>
      api<MarketStatus>(`/market-offer/${path}`, { method: "POST", body: JSON.stringify(body) }),
    // after an error too: the outcome may have been written down
    onSettled: () => client.invalidateQueries({ queryKey: [KEY] }),
  });
}

export const useSendOffer = () =>
  useMarketAction<
    UnitDayKey & { offer_ids: number[]; market_version: number | null; total_lots: number }
  >("send");

export const useCheckMarket = () => useMarketAction<UnitDayKey>("check");

export const useMarketResult = (at: UnitDayKey) =>
  useQuery({
    queryKey: [KEY, "result", at],
    queryFn: () => api<MarketResult>(`/market-offer/result?${address(at)}`),
    refetchInterval: 60_000,
  });
