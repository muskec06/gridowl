// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, download } from "./client";

export interface OfferIssue {
  code: string;
  level: "error" | "warning";
  periods: number[];
}

export type FileKind = "hourly_offer" | "schedule";

export interface OfferExport {
  kind: FileKind;
  file: string;
  sha256: string;
  at: string;
  by: string | null;
}

export interface Offer {
  id: number;
  settlement_unit_id: number;
  day: string;
  version: number;
  state: "draft" | "approved" | "cancelled";
  source: "forecast" | "manual" | "copy";
  min_price: number | null;
  max_price: number | null;
  /** They are the market's limits of the day. */
  prices_current: boolean;
  note: string | null;
  created_at: string;
  created_by: string | null;
  approved_at: string | null;
  approved_by: string | null;
  total_lots: number;
  total_mwh: number;
  rounding_mwh: number | null;
  hours: {
    hour: string;
    lots: number;
    mwh: number;
    forecast_mwh: number | null;
    last_week_mwh: number | null;
  }[];
  issues: OfferIssue[];
  /** Newest first. */
  exports: OfferExport[];
}

export type OfferChange = Pick<Offer, "note"> & { lots: number[] };

export interface OfferSettings {
  warn_forecast_percent: number;
  warn_week_percent: number;
}

/** Lot size of the day-ahead market. */
export const MWH_PER_LOT = 0.1;

type DeadlineName = "readings" | "forecast" | "prepared" | "approved" | "exported" | "scheduled";
/** `sent` stands in the place of `exported` where the connection may send, `notified` in that of
 * `scheduled`. */
export type StepName = DeadlineName | "sent" | "notified";

export interface LoopStep {
  step: StepName;
  done: boolean;
  at: string | null;
  due_at: string;
  /** Readings: hours with a value missing or only stood in for. */
  lacking_hours: number;
  /** Forecast: made without a model. */
  simple: boolean;
}

export interface UnitDay {
  settlement_unit_id: number;
  name: string;
  /** For a generation unit: the plant whose plan comes next. */
  plant_id: number | null;
  steps: LoopStep[];
}

/** Local clock time per step, HH:MM. */
export type Deadlines = Record<DeadlineName, string>;

const KEY = "offers";
const send = (method: string, body?: unknown) => ({
  method,
  body: body === undefined ? undefined : JSON.stringify(body),
});

/** Every version of a day, newest first. */
export const useOffers = (unit: number, day: string) =>
  useQuery({
    queryKey: [KEY, unit, day],
    queryFn: () => api<Offer[]>(`/offers?settlement_unit_id=${unit}&day=${day}`),
    refetchInterval: 60_000,
  });

function useOfferAction<T, R>(action: (input: T) => Promise<R>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSuccess: () => client.invalidateQueries({ queryKey: [KEY] }),
  });
}

export const useCreateOffer = () =>
  useOfferAction(
    (body: {
      settlement_unit_id: number;
      day: string;
      source: Offer["source"];
      lots?: number[];
      copy_of?: number;
    }) =>
      api<Offer>("/offers", send("POST", body)),
  );

export const useChangeOffer = () =>
  useOfferAction(({ id, body }: { id: number; body: OfferChange }) =>
    api<Offer>(`/offers/${id}`, send("PUT", body)),
  );

export const useApproveOffer = () =>
  useOfferAction((id: number) => api<Offer>(`/offers/${id}/approve`, send("POST")));

/** Makes and saves a file for a market screen; the backend writes it down. */
export const useExportOffer = () =>
  useOfferAction(({ id, kind }: { id: number; kind: FileKind }) =>
    download(`/offers/${id}/files/${kind}`, kind, send("POST")),
  );

/** The day closest to this one that has an offer. */
export const useNearestOffer = (unitId: number, day: string, enabled: boolean) =>
  useQuery({
    queryKey: [KEY, "nearest", unitId, day],
    queryFn: () =>
      api<{ day: string | null }>(`/offers/nearest?settlement_unit_id=${unitId}&day=${day}`),
    enabled,
  });

export const useOfferSettings = () =>
  useQuery({
    queryKey: [KEY, "settings"],
    queryFn: () => api<OfferSettings>("/offer-settings"),
  });

export const useSaveOfferSettings = () =>
  useOfferAction((body: OfferSettings) => api<OfferSettings>("/offer-settings", send("PUT", body)));

/** The daily loop of a delivery day, per consumption unit and per unit of plants. */
export const useDaySteps = (day: string) =>
  useQuery({
    queryKey: [KEY, "today", day],
    queryFn: () => api<UnitDay[]>(`/today?day=${day}`),
    staleTime: 0,
    refetchInterval: 60_000,
  });

export const FIRST_STEPS = [
  "party",
  "unit",
  "site",
  "meter",
  "readings",
  "forecast",
  "offer",
] as const;
export type FirstStep = (typeof FIRST_STEPS)[number];

/** From an empty organization to the first approved offer. */
export const useFirstSteps = () =>
  useQuery({
    queryKey: ["first-steps"],
    queryFn: () => api<{ step: FirstStep; done: boolean }[]>("/first-steps"),
    staleTime: 0,
  });

export const useDeadlines = () =>
  useQuery({ queryKey: [KEY, "deadlines"], queryFn: () => api<Deadlines>("/deadlines") });

export const useSaveDeadlines = () =>
  useOfferAction((body: Deadlines) => api<Deadlines>("/deadlines", send("PUT", body)));
