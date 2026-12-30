// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "./client";
import type { Direction } from "./masterData";

export interface SettledMonth {
  party_id: number;
  party: string;
  /** First day of the month. */
  period: string;
}

export const useSettledMonths = () =>
  useQuery({
    queryKey: ["settlement", "months"],
    queryFn: () => api<{ connected: boolean; months: SettledMonth[] }>("/settlement/months"),
  });

export type MeterState = "same" | "differs" | "empty" | "unread" | "unknown" | "absent";

export interface MeterMonth {
  code: string | null;
  /** Null: no meter here has this code. */
  meter_id: number | null;
  name: string | null;
  kind: Direction;
  state: MeterState;
  own_mwh: number | null;
  approved_mwh: number | null;
  /** Approved, with the share of the losses. */
  settled_mwh: number | null;
  /** Approved by the publication before this one. */
  previous_mwh: number | null;
  hours_apart: number;
  hours_not_approved: number;
  hours_not_read: number;
  hours_filled: number;
}

export interface Comparison {
  /** Newest first; the first one is compared. */
  versions: { version: string; published_at: string; received_at: string }[];
  meters: MeterMonth[];
}

export interface MonthKey {
  party_id: number;
  period: string;
}

const address = (at: MonthKey) => `party_id=${at.party_id}&period=${at.period}`;

export const useComparison = (at: MonthKey) =>
  useQuery({
    queryKey: ["settlement", "comparison", at],
    queryFn: () => api<Comparison>(`/settlement/comparison?${address(at)}`),
    placeholderData: keepPreviousData,
  });

export interface HourPair {
  hour: string;
  own_mwh: number | null;
  approved_mwh: number | null;
  /** The own value stands in for a late reading. */
  filled: boolean;
  apart: boolean;
}

export const useMeterHours = (at: MonthKey, meterId: number) =>
  useQuery({
    queryKey: ["settlement", "hours", at, meterId],
    queryFn: () => api<HourPair[]>(`/settlement/comparison/${meterId}?${address(at)}`),
  });
