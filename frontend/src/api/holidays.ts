// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export type DayType =
  | "normal"
  | "eve"
  | "first_day"
  | "religious"
  | "new_year"
  | "fixed"
  | "bridge";

export interface SpecialDay {
  day: string;
  type: DayType;
  /** Names a built-in holiday. */
  code: string | null;
  /** Given by the organization. */
  name: string | null;
  changed: boolean;
}

export const useHolidays = (year: number) =>
  useQuery({
    queryKey: ["holidays", year],
    queryFn: () => api<{ complete: boolean; days: SpecialDay[] }>(`/holidays?year=${year}`),
    placeholderData: keepPreviousData,
  });

/** Change a day, or with `null` put it back to the built-in calendar. */
export function useChangeDay() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ day, body }: { day: string; body: Record<string, unknown> | null }) =>
      api<void>(`/holidays/${day}`, {
        method: body ? "PUT" : "DELETE",
        body: body ? JSON.stringify(body) : undefined,
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["holidays"] }),
  });
}
