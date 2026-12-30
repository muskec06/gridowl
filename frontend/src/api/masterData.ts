// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export type Direction = "consumption" | "generation";

export interface Party {
  id: number;
  name: string;
  code: string | null;
  role: "generator" | "wholesale" | "retail" | null;
}

export interface Site {
  id: number;
  name: string;
  latitude: number;
  longitude: number;
}

export interface SettlementUnit {
  id: number;
  name: string;
  code: string | null;
  tpys_number: number | null;
  direction: Direction;
  party_id: number;
}

export interface Membership {
  id: number;
  settlement_unit_id: number;
  acting_party_id: number;
  valid_from: string;
  valid_to: string | null;
}

export interface Meter {
  id: number;
  name: string;
  external_id: string;
  serial: string | null;
  code: string | null;
  kind: Direction;
  source: "excel" | "aril";
  multiplier: number;
  /** A reading is late this many hours after its hour. */
  arrival_hours: number;
  site_id: number | null;
  settlement_unit_id: number | null;
  connector_account_id: number | null;
  active: boolean;
}

export interface Plant {
  id: number;
  name: string;
  technology: "hydro" | "solar";
  license_type: "licensed" | "unlicensed";
  installed_mw: number;
  meter_id: number | null;
  settlement_unit_id: number | null;
  schedule_notification: boolean;
}

export interface ConnectorAccount {
  id: number;
  name: string;
  kind: "aril" | "gop" | "tpys" | "epys";
  base_url: string;
  user_name: string;
  enabled: boolean;
  party_id: number | null;
  mode: "prepare" | "approve" | "auto";
  last_ok_at: string | null;
  last_error_at: string | null;
  last_error: string | null;
}

/** Record type of every master data collection, by its address. */
export interface Collections {
  parties: Party;
  sites: Site;
  "settlement-units": SettlementUnit;
  memberships: Membership;
  meters: Meter;
  plants: Plant;
  "connector-accounts": ConnectorAccount;
}

export type CollectionName = keyof Collections;

export const useCollection = <N extends CollectionName>(name: N) =>
  useQuery({ queryKey: [name], queryFn: () => api<Collections[N][]>(`/${name}`) });

export function useSave<N extends CollectionName>(name: N) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: number | null; body: Record<string, unknown> }) =>
      api<Collections[N]>(id === null ? `/${name}` : `/${name}/${id}`, {
        method: id === null ? "POST" : "PUT",
        body: JSON.stringify(body),
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: [name] }),
  });
}

export const useTestConnection = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (account: ConnectorAccount) =>
      api<unknown[]>(`/connector-accounts/${account.id}/test`, { method: "POST" }),
    onSettled: () => client.invalidateQueries({ queryKey: ["connector-accounts"] }),
  });
};

/** Fetch readings of a meter from its portal for market days first..last. */
export const useSyncMeter = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, first, last }: { id: number; first: string; last: string }) =>
      api<{ new: number; changed: number }>(`/meters/${id}/sync`, {
        method: "POST",
        body: JSON.stringify({ first, last }),
      }),
    onSettled: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: ["connector-accounts"] }),
        client.invalidateQueries({ queryKey: ["readings"] }),
      ]),
  });
};
