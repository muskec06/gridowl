// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import type { DayRange } from "@/lib/range";
import { api } from "./client";
import type { Direction } from "./masterData";

export type Step = "hour" | "day" | "month";

/** Sum of meter hours over an hour, a market day or a month. */
export interface Bucket {
  start: string;
  expected: number;
  present: number;
  estimated: number;
  filled: number;
  /** Those of the filled that a device on site counted. */
  field: number;
  complete: boolean;
  consumption_mwh: number | null;
  generation_mwh: number | null;
}

export interface MeterStatus {
  meter_id: number;
  last_hour: string | null;
  late: boolean;
  since: string | null;
}

const MINUTE = 60_000;
const shared = { refetchInterval: MINUTE, placeholderData: keepPreviousData };
const query = ({ from, to }: DayRange) => `from=${from}&to=${to}`;

export const useMeterReadings = (id: number, range: DayRange, step: Step) =>
  useQuery({
    ...shared,
    queryKey: ["readings", "meter", id, range, step],
    queryFn: () => api<Bucket[]>(`/meters/${id}/readings?${query(range)}&step=${step}`),
  });

export interface PlantBucket extends Bucket {
  /** Hours with more energy than the installed power can make. */
  above: number;
}

export interface PlantStatus {
  plant_id: number;
  /** Whether there is a meter to look at. */
  metered: boolean;
  last_hour: string | null;
  last_mwh: number | null;
  late: boolean;
  today_mwh: number | null;
  month_mwh: number | null;
  stand_ins: boolean;
  /** Capacity factor of the last 30 whole days, 0 to 1, and of the same days a year ago. */
  factor: number | null;
  year_ago: number | null;
}

export const usePlantReadings = (id: number, range: DayRange, step: Step) =>
  useQuery({
    ...shared,
    queryKey: ["readings", "plant", id, range, step],
    queryFn: () => api<PlantBucket[]>(`/plants/${id}/readings?${query(range)}&step=${step}`),
  });

export const usePlantStatus = () =>
  useQuery({
    ...shared,
    queryKey: ["readings", "plants"],
    queryFn: () => api<PlantStatus[]>("/plants/status"),
  });

export const useMeterStatus = () =>
  useQuery({
    ...shared,
    queryKey: ["readings", "status"],
    queryFn: () => api<MeterStatus[]>("/meters/status"),
  });

export interface MeterRate {
  meter_id: number;
  /** Hours whose reading should have arrived, and those that have. */
  days: { day: string; due: number; arrived: number }[];
}

/** Longest range of the reading rate. */
export const RATE_DAYS = 400;

export const useReadingRate = (range: DayRange) =>
  useQuery({
    ...shared,
    queryKey: ["readings", "rate", range],
    queryFn: () => api<MeterRate[]>(`/readings/rate?${query(range)}`),
  });

export const useTotalReadings = (kind: Direction, range: DayRange, step: Step) =>
  useQuery({
    ...shared,
    queryKey: ["readings", "total", kind, range, step],
    queryFn: () => api<Bucket[]>(`/readings/total?${query(range)}&kind=${kind}&step=${step}`),
  });

export const energy = (bucket: Bucket, kind: Direction) =>
  kind === "consumption" ? bucket.consumption_mwh : bucket.generation_mwh;
