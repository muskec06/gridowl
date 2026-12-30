// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "./client";
import type { SystemDirection } from "./market";

export interface Participant {
  id: number;
  name: string;
}

/** Sums over the hours that have an amount. */
export interface ImbalanceDay {
  day: string;
  /** No matching result here: the approved offers stand in for it. */
  from_offers: boolean;
  /** Units without an approved offer, when offers stand in. */
  lacking: string[];
  hours: number;
  approved_hours: number;
  provisional: boolean;
  metered_mwh: number;
  surplus_mwh: number;
  shortage_mwh: number;
  /** TRY; to receive positive, to pay negative. */
  amount: number;
  /** TRY, against having traded the same energy day-ahead. */
  cost: number;
}

export interface ImbalanceHour {
  hour: string;
  /** Purchase positive, sale negative. */
  matched_mwh: number | null;
  /** Supply positive, withdrawal negative. */
  metered_mwh: number | null;
  approved: boolean;
  instructed_mwh: number;
  imbalance_mwh: number | null;
  ptf: number | null;
  smf: number | null;
  direction: SystemDirection | null;
  price: number | null;
  amount: number | null;
  cost: number | null;
  provisional: boolean;
}

export const useImbalanceParticipants = (day: string) =>
  useQuery({
    queryKey: ["imbalance", "participants", day],
    queryFn: () => api<Participant[]>(`/settlement/imbalance/participants?day=${day}`),
    placeholderData: keepPreviousData,
  });

/** The days of the month that holds the day, up to it. */
export const useImbalanceMonth = (partyId: number | undefined, day: string) =>
  useQuery({
    queryKey: ["imbalance", "month", partyId, day],
    queryFn: () =>
      api<ImbalanceDay[]>(`/settlement/imbalance/month?party_id=${partyId}&day=${day}`),
    enabled: partyId !== undefined,
    placeholderData: keepPreviousData,
  });

export const useImbalanceHours = (partyId: number, day: string) =>
  useQuery({
    queryKey: ["imbalance", "hours", partyId, day],
    queryFn: () =>
      api<ImbalanceHour[]>(`/settlement/imbalance/day?party_id=${partyId}&day=${day}`),
    placeholderData: keepPreviousData,
  });
