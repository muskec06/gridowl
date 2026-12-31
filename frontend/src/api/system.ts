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
