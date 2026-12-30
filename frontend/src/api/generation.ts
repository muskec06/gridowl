// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DayRange } from "@/lib/range";
import { api, download } from "./client";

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

export interface PlanIssue {
  code: "day_passed" | "above_available" | "empty";
  blocking: boolean;
  periods: number[];
}

/** One version of what a plant is meant to give on a day. */
export interface Plan {
  id: number;
  plant_id: number;
  day: string;
  version: number;
  state: "draft" | "approved" | "cancelled";
  source: "manual" | "yesterday" | "available" | "copy";
  note: string | null;
  created_at: string;
  created_by: string | null;
  approved_at: string | null;
  approved_by: string | null;
  total_mwh: number;
  hours: { hour: string; mw: number; available_mw: number }[];
  issues: PlanIssue[];
  /** KGÜP files, newest first. */
  exports: { file: string; sha256: string; at: string; by: string | null }[];
}

/** Every version of a day, newest first. */
export const usePlans = (plantId: number, day: string) =>
  useQuery({
    // under "outages": what is available decides what a plan may hold
    queryKey: ["outages", "plans", plantId, day],
    queryFn: () => api<Plan[]>(`/plans?plant_id=${plantId}&day=${day}`),
    refetchInterval: 60_000,
  });

function usePlanAction<T, R>(action: (input: T) => Promise<R>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSuccess: () => client.invalidateQueries({ queryKey: ["outages"] }),
  });
}

export const useCreatePlan = () =>
  usePlanAction(
    (body: { plant_id: number; day: string; source: Plan["source"]; copy_of?: number }) =>
      api<Plan>("/plans", { method: "POST", body: JSON.stringify(body) }),
  );

export const useChangePlan = () =>
  usePlanAction(({ id, ...body }: { id: number; mw: number[]; note: string | null }) =>
    api<Plan>(`/plans/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  );

export const useApprovePlan = () =>
  usePlanAction((id: number) => api<Plan>(`/plans/${id}/approve`, { method: "POST" }));

/** Makes and saves the KGÜP file; the backend writes it down. */
export const useExportPlan = () =>
  usePlanAction((id: number) => download(`/plans/${id}/file`, "KGUP.csv", { method: "POST" }));
