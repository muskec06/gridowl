// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DayRange } from "@/lib/range";
import { api } from "./client";

export type OutageReason = "maintenance" | "fault" | "water" | "other";

/** A time in which a plant cannot give its installed power. */
export interface Outage {
  id: number;
  plant_id: number;
  start_at: string;
  /** null: nobody knows yet. */
  end_at: string | null;
  available_mw: number;
  reason: OutageReason;
  note: string | null;
  withdrawn: boolean;
}

/** Longest range of the availability. */
export const AVAILABILITY_DAYS = 62;

export const useOutages = () =>
  useQuery({
    queryKey: ["outages"],
    queryFn: () => api<Outage[]>("/outages"),
    refetchInterval: 60_000, // what is running also changes with the clock
  });

export const useSaveOutage = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: number | null; body: Record<string, unknown> }) =>
      api<Outage>(id === null ? "/outages" : `/outages/${id}`, {
        method: id === null ? "POST" : "PUT",
        body: JSON.stringify(body),
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["outages"] }),
  });
};

/** MW the plant can give in every hour of the range. */
export const useAvailability = (plantId: number, range: DayRange, enabled = true) =>
  useQuery({
    // under "outages", so a saved outage refreshes it
    queryKey: ["outages", "available", plantId, range],
    queryFn: () =>
      api<{ start: string; mw: number }[]>(
        `/plants/${plantId}/availability?from=${range.from}&to=${range.to}`,
      ),
    placeholderData: keepPreviousData,
    enabled,
  });
