// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import type { MarketStatus, Sending, UnitDayKey } from "./marketOffer";

/** KGÜP or EAK. */
export type NoticeKind = "schedule" | "availability";
export interface NoticeKey extends UnitDayKey {
  kind: NoticeKind;
}

export interface NoticeSending
  extends Pick<Sending, "state" | "started_at" | "started_by" | "checked_at" | "error" | "message"> {
  /** It was at TPYS already, not sent from here. */
  found: boolean;
  /** Per hour; production positive, consumption negative. */
  megawatts: number[];
  /** Of an EAK that was changed after its window. */
  explanation: string | null;
}

export interface Notice {
  kind: NoticeKind;
  /** TPYS was seen to hold what is approved now. */
  current: boolean;
  last: NoticeSending | null;
}

export interface NoticeStatus {
  participant: string;
  /** Null: the participant has no connection to TPYS. */
  mode: MarketStatus["mode"];
  notices: Notice[];
}

/** Reasons that TPYS knows for power that is not available. */
export const REASONS = [
  "source",
  "climate",
  "own_use",
  "force_majeure",
  "external",
  "safety",
] as const;
export type Reason = (typeof REASONS)[number];

export interface NoticePreview {
  participant: string;
  unit: string;
  megawatts: number[];
  held: number[] | null;
  /** The EAK at TPYS, for a KGÜP. */
  limit: number[] | null;
  /** MW below the installed power, for an EAK. */
  lacking: number[];
  needs_reason: boolean;
  /** The window has closed: the stored EAK changes only with an explanation. */
  justified: boolean;
  /** First hours that have begun and keep what TPYS holds. */
  fixed: number;
  /** Periods with an EAK lower than the KGÜP at TPYS. */
  below: number[];
  problems: string[];
  seen: string;
}

const KEY = "system-notice";
const address = ({ settlement_unit_id, day }: UnitDayKey) =>
  `settlement_unit_id=${settlement_unit_id}&day=${day}`;

/** `basis` names the approved version, so that an approval asks again. */
export const useNotices = (at: UnitDayKey, basis: string) =>
  useQuery({
    queryKey: [KEY, at, basis],
    queryFn: () => api<NoticeStatus>(`/system-notice?${address(at)}`),
    refetchInterval: (query) =>
      query.state.data?.notices.some(({ last }) => last?.state === "sending") ? 5_000 : 60_000,
  });

/** Asks TPYS itself, each time the dialog opens. */
export const useNoticePreview = (at: NoticeKey) =>
  useQuery({
    queryKey: ["system-notice-preview", at],
    queryFn: () => api<NoticePreview>(`/system-notice/preview?${address(at)}&kind=${at.kind}`),
    staleTime: 0,
    gcTime: 0,
    retry: false,
    refetchOnWindowFocus: false,
  });

function useNoticeAction<T>(path: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: T) =>
      api<NoticeStatus>(`/system-notice/${path}`, { method: "POST", body: JSON.stringify(body) }),
    // after an error too: the outcome may have been written down
    onSettled: () => client.invalidateQueries({ queryKey: [KEY] }),
  });
}

export const useSendNotice = () =>
  useNoticeAction<
    NoticeKey & {
      seen: string;
      total_mwh: number;
      reason: Reason | null;
      explanation: string | null;
    }
  >("send");

export const useCheckNotice = () => useNoticeAction<NoticeKey>("check");

export interface Instructions {
  connected: boolean;
  items: {
    number: string;
    regulation: "up" | "down";
    start_at: string;
    end_at: string;
    megawatts: number;
  }[];
  /** MW per hour by which they move the schedule; less is negative. */
  change: number[];
  /** Plants that share the unit's schedule. */
  plants: number;
}

export const useInstructions = (at: UnitDayKey, enabled: boolean) =>
  useQuery({
    queryKey: [KEY, "instructions", at],
    queryFn: () => api<Instructions>(`/system-notice/instructions?${address(at)}`),
    enabled,
    refetchInterval: 60_000,
  });
