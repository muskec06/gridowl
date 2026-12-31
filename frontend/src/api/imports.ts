// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

/** A file, or one meter of it. */
export interface FileReport {
  file_name: string;
  /** Name of the described layout; null for the built-in one. */
  layout: string | null;
  problem: string | null;
  problem_row: number | null;
  external_id: string | null;
  meter_id: number | null;
  meter_name: string | null;
  first: string | null;
  last: string | null;
  new: number;
  changed: number;
  unchanged: number;
  not_arrived: number;
  /** Hours without some of their quarters. */
  incomplete: number;
  total_mwh: number;
}

export interface ImportReport {
  stored: boolean;
  files: FileReport[];
}

export const ROLES = ["date", "time", "consumption", "generation", "meter"] as const;
export type Role = (typeof ROLES)[number];

export interface LayoutRest {
  sheet: string | null;
  header_row: number;
  meter_from: "column" | "file_name" | "choice";
  unit: "kWh" | "MWh";
  minutes: 15 | 60;
  /** What the written time is: the beginning or the end of the period, or its number. */
  clock: "start" | "end" | "number";
}

/** How the workbooks of a portal are written. A column is known by its heading. */
export type Layout = LayoutRest & { zero_missing: boolean } & Record<
    Role,
    { index: number; name: string } | null
  >;

export interface SavedLayout {
  id: number;
  name: string;
  spec: Layout;
}

export interface Workbook {
  /** The first rows of each sheet. */
  sheets: Record<string, string[][]>;
  draft: LayoutRest & Record<Role, number | null>;
}

const LAYOUTS = ["import-layouts"];

function send(
  files: File[],
  confirm: boolean,
  given: { layout?: Layout; meters?: Record<string, number> },
) {
  const body = new FormData();
  for (const file of files) body.append("files", file);
  for (const [name, value] of Object.entries(given)) body.append(name, JSON.stringify(value));
  return api<ImportReport>(`/imports/meter-excel?confirm=${confirm}`, { method: "POST", body });
}

interface ImportRequest {
  files: File[];
  confirm: boolean;
  /** File name → meter, for files that do not say it. */
  meters: Record<string, number>;
}

/** Preview the files, or store them with `confirm`. */
export function useMeterImport() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ files, confirm, meters }: ImportRequest) => send(files, confirm, { meters }),
    onSuccess: (report) =>
      report.stored ? client.invalidateQueries({ queryKey: ["readings"] }) : undefined,
  });
}

const fileKey = (file: File) => [file.name, file.size, file.lastModified];

export const useWorkbook = (file: File) =>
  useQuery({
    queryKey: ["workbook", ...fileKey(file)],
    queryFn: () => {
      const body = new FormData();
      body.append("file", file);
      return api<Workbook>("/imports/inspect", { method: "POST", body });
    },
    staleTime: Infinity,
  });

/** What the file gives with a layout that is not saved yet. */
export const useLayoutTrial = (file: File, layout: Layout | null) =>
  useQuery({
    queryKey: ["layout-trial", ...fileKey(file), layout],
    queryFn: () => send([file], false, { layout: layout! }),
    enabled: layout !== null,
    placeholderData: keepPreviousData,
  });

export const useLayouts = () =>
  useQuery({ queryKey: LAYOUTS, queryFn: () => api<SavedLayout[]>("/import-layouts") });

export function useSaveLayout() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { name: string; spec: Layout }) =>
      api<SavedLayout>("/import-layouts", { method: "POST", body: JSON.stringify(body) }),
    onSuccess: () => client.invalidateQueries({ queryKey: LAYOUTS }),
  });
}

export function useDeleteLayout() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<void>(`/import-layouts/${id}`, { method: "DELETE" }),
    onSuccess: () => client.invalidateQueries({ queryKey: LAYOUTS }),
  });
}
