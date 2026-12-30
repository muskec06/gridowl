// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export interface FileReport {
  file_name: string;
  problem: string | null;
  problem_row: number | null;
  external_id: string | null;
  meter_id: number | null;
  meter_name: string | null;
  year: number | null;
  month: number | null;
  new: number;
  changed: number;
  unchanged: number;
  not_arrived: number;
  total_mwh: number;
}

export interface ImportReport {
  stored: boolean;
  files: FileReport[];
}

/** Preview the files, or store them with `confirm`. */
export function useMeterImport() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ files, confirm }: { files: File[]; confirm: boolean }) => {
      const body = new FormData();
      for (const file of files) body.append("files", file);
      return api<ImportReport>(`/imports/meter-excel?confirm=${confirm}`, { method: "POST", body });
    },
    onSuccess: (report) =>
      report.stored ? client.invalidateQueries({ queryKey: ["readings"] }) : undefined,
  });
}
