// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, download } from "./client";

export interface ShadowSide {
  offered_mwh: number;
  error_mwh: number;
  /** Null while a price is missing. */
  cost: number | null;
}

export interface ShadowHour {
  hour: string;
  metered_mwh: number | null;
  given_mwh: number | null;
  ours_mwh: number | null;
  given_cost: number | null;
  ours_cost: number | null;
  provisional: boolean;
}

/** The sums are over the hours that have both offers and the energy. */
export interface ShadowDay {
  day: string;
  /** What stands for gridowl's offer; null when there is none. */
  source: "approved" | "forecast" | null;
  given: boolean;
  compared: number;
  metered_mwh: number;
  provisional: boolean;
  given_side: ShadowSide;
  ours_side: ShadowSide;
  /** TRY that gridowl's offer would have cost less; below zero, more. */
  saved: number | null;
  hours: ShadowHour[];
}

const KEY = "shadow";
const address = (unitId: number, period: string) =>
  `settlement_unit_id=${unitId}&period=${period}`;

export const useShadowMonth = (unitId: number, period: string) =>
  useQuery({
    queryKey: [KEY, "month", unitId, period],
    queryFn: () => api<ShadowDay[]>(`/settlement/shadow?${address(unitId, period)}`),
    placeholderData: keepPreviousData,
  });

/** The comparison of a month, or the month to fill in. */
export const useShadowFile = () =>
  useMutation({
    mutationFn: ({ unitId, period, blank }: { unitId: number; period: string; blank?: boolean }) =>
      download(
        `${blank ? "/given-offers/file" : "/settlement/shadow/file"}?${address(unitId, period)}`,
        `${period.slice(0, 7)}.xlsx`,
      ),
  });

export const useGivenOffer = (unitId: number, day: string) =>
  useQuery({
    queryKey: [KEY, "given", unitId, day],
    queryFn: () =>
      api<{ lots: number[] | null }>(`/given-offers?settlement_unit_id=${unitId}&day=${day}`),
  });

function useChange<V, R>(mutationFn: (value: V) => Promise<R>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn,
    onSuccess: () => client.invalidateQueries({ queryKey: [KEY] }),
  });
}

/** `lots: null` takes the day back. */
export const usePutGiven = () =>
  useChange((value: { settlement_unit_id: number; day: string; lots: number[] | null }) =>
    api<void>("/given-offers", { method: "PUT", body: JSON.stringify(value) }),
  );

export const useGivenFile = () =>
  useChange(({ unitId, file }: { unitId: number; file: File }) => {
    const body = new FormData();
    body.append("file", file);
    return api<{ days: number; changed: number }>(
      `/given-offers/file?settlement_unit_id=${unitId}`,
      { method: "POST", body },
    );
  });
