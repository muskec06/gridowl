// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export type Direction = "consumption" | "generation";

export interface Party {
  id: number;
  name: string;
  code: string | null;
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
  kind: Direction;
  source: "excel" | "aril";
  multiplier: number;
  site_id: number | null;
  settlement_unit_id: number | null;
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

/** Record type of every master data collection, by its address. */
export interface Collections {
  parties: Party;
  sites: Site;
  "settlement-units": SettlementUnit;
  memberships: Membership;
  meters: Meter;
  plants: Plant;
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
