// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export interface ForecastRun {
  id: number;
  day: string;
  issued_at: string;
  method: "model" | "week_mean";
  /** Why it is not the model's. */
  reason: string | null;
  model_version: number | null;
  known_until: string;
  filled_share: number;
  correction: number;
  values: { hour: string; mwh: number; uncorrected_mwh: number }[];
}

export interface ForecastDay {
  can_issue: boolean;
  issues: number;
  run: ForecastRun | null;
  hours: {
    hour: string;
    actual_mwh: number | null;
    provisional: boolean;
    temperature: number | null;
  }[];
}

export interface Accuracy {
  mape: number | null;
  bias: number | null;
  days: { day: string; forecast_mwh: number; actual_mwh: number | null; mape: number | null }[];
  by_hour: (number | null)[];
}

export interface ForecastModel {
  id: number;
  settlement_unit_id: number;
  version: number;
  trained_at: string;
  first_day: string;
  last_day: string;
  metrics: { mape: number; bias: number; naive_mape: number; rows: number };
  active: boolean;
}

export type Method = "forecast" | "uncorrected" | "last_day" | "last_week" | "week_mean";

export interface Backtest {
  id: number;
  created_at: string;
  first_day: string;
  last_day: string;
  horizon: number;
  results: {
    methods: Record<Method, { mape: number; daily_mape: number; bias: number; hours: number }>;
    improvement: number;
  };
}

const KEY = "forecast";
const shared = { refetchInterval: 60_000, placeholderData: keepPreviousData };

export const useForecastDay = (unit: number, day: string) =>
  useQuery({
    ...shared,
    queryKey: [KEY, "day", unit, day],
    queryFn: () => api<ForecastDay>(`/forecast/days/${day}?settlement_unit_id=${unit}`),
  });

export const useAccuracy = (unit: number, days: number) =>
  useQuery({
    ...shared,
    queryKey: [KEY, "accuracy", unit, days],
    queryFn: () => api<Accuracy>(`/forecast/accuracy?settlement_unit_id=${unit}&days=${days}`),
  });

export const useModels = () =>
  useQuery({
    ...shared,
    queryKey: [KEY, "models"],
    queryFn: () => api<ForecastModel[]>("/forecast/models"),
  });

export const useBacktests = (unit: number) =>
  useQuery({
    ...shared,
    queryKey: [KEY, "backtests", unit],
    queryFn: () => api<Backtest[]>(`/forecast/backtests?settlement_unit_id=${unit}`),
  });

function useForecastAction<T>(action: (input: T) => Promise<unknown>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSuccess: () => client.invalidateQueries({ queryKey: [KEY] }),
  });
}

export const useIssue = () =>
  useForecastAction((body: { settlement_unit_id: number; day: string }) =>
    api<ForecastRun>("/forecast/runs", { method: "POST", body: JSON.stringify(body) }),
  );

export const useActivate = () =>
  useForecastAction((id: number) =>
    api<ForecastModel>(`/forecast/models/${id}/activate`, { method: "POST" }),
  );
