// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { api } from "./client";

export interface AuditEntry {
  id: number;
  at: string;
  /** Null: gridowl itself. */
  person: string | null;
  action: string;
  object_type: string;
  object_id: string | null;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
}

export interface AuditFilter {
  first: string;
  last: string;
  person: string;
  objectType: string;
}

export function useAudit({ first, last, person, objectType }: AuditFilter) {
  return useInfiniteQuery({
    queryKey: ["audit", first, last, person, objectType],
    queryFn: ({ pageParam }) => {
      const query = new URLSearchParams({ first, last });
      if (person) query.set("person", person);
      if (objectType) query.set("object_type", objectType);
      if (pageParam) query.set("before", String(pageParam));
      return api<{ entries: AuditEntry[]; more: boolean }>(`/audit?${query}`);
    },
    initialPageParam: 0,
    getNextPageParam: (page) => (page.more ? page.entries.at(-1)?.id : undefined),
  });
}

export const useAuditFilters = () =>
  useQuery({
    queryKey: ["audit-filters"],
    queryFn: () =>
      api<{ people: { id: number; name: string }[]; object_types: string[] }>("/audit/filters"),
  });
