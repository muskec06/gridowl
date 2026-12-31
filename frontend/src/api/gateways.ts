// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export const QUANTITIES = [
  "energy_in",
  "energy_out",
  "reactive_inductive",
  "reactive_capacitive",
  "power",
  "voltage",
  "power_factor",
] as const;
export type Quantity = (typeof QUANTITIES)[number];

/** The unit a quantity is sent in, after its multiplier. */
export const UNIT: Record<Quantity, string> = {
  energy_in: "kWh",
  energy_out: "kWh",
  reactive_inductive: "kvarh",
  reactive_capacitive: "kvarh",
  power: "kW",
  voltage: "V",
  power_factor: "",
};

export interface Channel {
  id: number;
  tag: string;
  /** Null until a person said what it is. */
  quantity: Quantity | null;
  multiplier: number;
  meter_id: number | null;
  plant_id: number | null;
  last_at: string | null;
  last_value: number | null;
}

export interface Gateway {
  id: number;
  name: string;
  site_id: number;
  has_key: boolean;
  last_seen_at: string | null;
  /** Above zero: its clock is ahead. */
  clock_off_seconds: number | null;
  clock_wrong: boolean;
  channels: Channel[];
}

/** Shown once; gridowl keeps only a hash. */
export interface GatewayKey {
  id: number;
  key: string;
}

const KEY = "gateways";

export const useGateways = () =>
  useQuery({ queryKey: [KEY], queryFn: () => api<Gateway[]>("/gateways"), refetchInterval: 60_000 });

function useChange<V, R>(mutationFn: (value: V) => Promise<R>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn,
    onSuccess: () => client.invalidateQueries({ queryKey: [KEY] }),
  });
}

/** A new one answers with its key. */
export const useSaveGateway = () =>
  useChange(({ id, body }: { id: number | null; body: { name: string; site_id: number } }) =>
    id === null
      ? api<GatewayKey | Gateway>("/gateways", { method: "POST", body: JSON.stringify(body) })
      : api<Gateway>(`/gateways/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  );

export const useNewKey = () =>
  useChange((id: number) => api<GatewayKey>(`/gateways/${id}/key`, { method: "POST" }));

export const useWithdrawKey = () =>
  useChange((id: number) => api<void>(`/gateways/${id}/key`, { method: "DELETE" }));

export type ChannelMeaning = Pick<Channel, "quantity" | "multiplier" | "meter_id" | "plant_id">;

export const useNameChannel = () =>
  useChange(({ id, body }: { id: number; body: ChannelMeaning }) =>
    api<Channel>(`/gateway-channels/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  );
