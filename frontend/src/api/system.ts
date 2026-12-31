// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export interface Backups {
  on: boolean;
  late: boolean;
  busy: boolean;
  failed_at: string | null;
  backups: { at: string; size: number }[];
}

export interface System {
  version: string;
  started_at: string;
  parts: Record<string, boolean>;
  mail: boolean;
  disks: { total: number; free: number; tight: boolean }[];
  sources: { name: "ptf" | "smf" | "weather"; on: boolean; newest: string | null; silent: boolean }[];
  /** Counts only: what another company does is not shown. */
  organizations: {
    id: number;
    name: string;
    active: boolean;
    failed_jobs: number;
    late_jobs: number;
    silent_connections: number;
  }[];
}

export const useSystem = () =>
  useQuery({
    queryKey: ["system"],
    queryFn: () => api<System>("/system"),
    refetchInterval: 60_000,
  });

const BACKUPS = ["backups"];

export const useBackups = () =>
  useQuery({
    queryKey: BACKUPS,
    queryFn: () => api<Backups>("/backups"),
    refetchInterval: ({ state }) => (state.data?.busy ? 2_000 : 60_000),
  });

export function useBackUpNow() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api("/backups", { method: "POST" }),
    onSettled: () => client.invalidateQueries({ queryKey: BACKUPS }),
  });
}
