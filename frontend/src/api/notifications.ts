// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export const KINDS = [
  "forecast_ready",
  "forecast_fallback",
  "readings_late",
  "job_failed",
  "offer_due",
  "send_trouble",
  "notice_trouble",
  "eak_outdated",
  "settlement_changed",
  "field_differs",
  "left_schedule",
  "invoice_due",
  "collateral_short",
  "job_late",
  "source_silent",
  "disk_full",
  "backup_late",
] as const;
export type Kind = (typeof KINDS)[number];

export interface Notification {
  id: number;
  kind: Kind;
  /** Market day on which it happened. */
  day: string;
  data: {
    unit?: string;
    unit_id?: number;
    plant_id?: number;
    /** Delivery day. */
    day?: string;
    due_at?: string;
    count?: number;
    jobs?: number;
    source?: string;
    job?: string;
    party_id?: number;
    /** First day of a settled month. */
    month?: string;
  };
  created_at: string;
  read_at: string | null;
}

export interface NotificationSettings {
  email: boolean;
  muted: Kind[];
}

const LIST = ["notifications", "list"];
const SETTINGS = ["notifications", "settings"];

export const useNotifications = () =>
  useQuery({
    queryKey: LIST,
    queryFn: () => api<{ unread: number; items: Notification[] }>("/notifications"),
    refetchInterval: 30_000,
  });

export function useMarkRead() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (upTo: number) =>
      api<void>("/notifications/read", { method: "POST", body: JSON.stringify({ up_to: upTo }) }),
    onSuccess: () => client.invalidateQueries({ queryKey: LIST }),
  });
}

type StoredSettings = NotificationSettings & { mail_server: boolean };

export const useNotificationSettings = () =>
  useQuery({
    queryKey: SETTINGS,
    queryFn: () => api<StoredSettings>("/notification-settings"),
  });

export function useSaveNotificationSettings() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: NotificationSettings) =>
      api<StoredSettings>("/notification-settings", { method: "PUT", body: JSON.stringify(body) }),
    onSuccess: (stored) => client.setQueryData(SETTINGS, stored),
  });
}
