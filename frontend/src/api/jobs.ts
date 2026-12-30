// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export type RunState = "queued" | "running" | "ok" | "failed";

export interface JobRun {
  id: number;
  job_id: number;
  kind: string;
  planned_for: string | null;
  target_day: string;
  backfill: boolean;
  state: RunState;
  started_at: string | null;
  finished_at: string | null;
  summary: Record<string, number>;
  error: string | null;
}

export interface Job {
  id: number;
  kind: string;
  schedule: string;
  enabled: boolean;
  /** A past day can be done again. */
  by_day: boolean;
  next_run_at: string | null;
  last_run: JobRun | null;
}

const open = (run: JobRun | null | undefined) => run?.state === "queued" || run?.state === "running";
/** Looks often while something runs, otherwise twice a minute. */
const pace = (busy: boolean) => (busy ? 1500 : 30_000);

export const useJobs = () =>
  useQuery({
    queryKey: ["jobs"],
    queryFn: () => api<Job[]>("/jobs"),
    refetchInterval: ({ state }) => pace(!!state.data?.some((job) => open(job.last_run))),
  });

export const useRuns = () =>
  useQuery({
    queryKey: ["jobs", "runs"],
    queryFn: () => api<JobRun[]>("/jobs/runs"),
    refetchInterval: ({ state }) => pace(!!state.data?.some(open)),
  });

export const useRunLog = (run: JobRun) =>
  useQuery({
    queryKey: ["jobs", "log", run.id, run.state],
    queryFn: () => api<{ log: string }>(`/jobs/runs/${run.id}/log`),
  });

export function useRunJob() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, days }: { id: number; days?: { first: string; last: string } }) =>
      api<JobRun[]>(`/jobs/${id}/run`, { method: "POST", body: JSON.stringify(days ?? {}) }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["jobs"] }),
  });
}

export function useSaveJob() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: number; schedule: string; enabled: boolean }) =>
      api<Job>(`/jobs/${id}`, { method: "PUT", body: JSON.stringify(body) }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["jobs"] }),
  });
}
