// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export const PARAMETERS = [
  "day_ahead_max",
  "day_ahead_min",
  "balancing_max",
  "floor",
  "fee",
  "same_way",
  "other_way",
  "tolerance_consumption",
  "tolerance_solar",
  "tolerance_other",
  "tolerance_unlicensed",
  "deviation_consumption",
  "deviation_licensed",
  "deviation_unlicensed",
  "deviation_floor",
] as const;
export type ParameterKind = (typeof PARAMETERS)[number];

export interface MarketParameter {
  /** Null: came with gridowl. */
  id: number | null;
  kind: ParameterKind;
  valid_from: string;
  value: number;
  source: string;
  in_force: boolean;
  upcoming: boolean;
  removable: boolean;
}

export type NewParameter = Pick<MarketParameter, "kind" | "valid_from" | "value" | "source">;

const KEY = ["market-parameters"];

export const useMarketParameters = () =>
  useQuery({ queryKey: KEY, queryFn: () => api<MarketParameter[]>("/market-parameters") });

/** Adds a number, or takes an added one back by its id. */
export function useChangeParameter() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (change: NewParameter | number) =>
      typeof change === "number"
        ? api<void>(`/market-parameters/${change}`, { method: "DELETE" })
        : api<void>("/market-parameters", { method: "POST", body: JSON.stringify(change) }),
    // offers are checked against them, and the imbalance is priced with them
    onSuccess: () => client.invalidateQueries(),
  });
}
