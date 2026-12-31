// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import {
  Building,
  Cable,
  Factory,
  Layers,
  MapPin,
  Users,
  CalendarCheck,
  ChartCandlestick,
  Gauge,
  ListChecks,
  type LucideIcon,
  Diff,
  Receipt,
  FileChartColumn,
  Scale,
  Settings,
  TableProperties,
  TrendingUp,
  Zap,
} from "lucide-react";
import type { CollectionName } from "@/api/masterData";

export type PageKey =
  | "today"
  | "meters"
  | "forecast"
  | "offers"
  | "generation"
  | "market"
  | "imbalance"
  | "settlement"
  | "report"
  | "payments"
  | "jobs"
  | "settings";

export const PAGES: { key: PageKey; path: string; icon: LucideIcon }[] = [
  { key: "today", path: "/", icon: CalendarCheck },
  { key: "meters", path: "/meters", icon: Gauge },
  { key: "forecast", path: "/forecast", icon: TrendingUp },
  { key: "offers", path: "/offers", icon: TableProperties },
  { key: "generation", path: "/generation", icon: Zap },
  { key: "market", path: "/market", icon: ChartCandlestick },
  { key: "imbalance", path: "/imbalance", icon: Diff },
  { key: "settlement", path: "/settlement", icon: Scale },
  { key: "report", path: "/report", icon: FileChartColumn },
  { key: "payments", path: "/payments", icon: Receipt },
  { key: "jobs", path: "/jobs", icon: ListChecks },
  { key: "settings", path: "/settings", icon: Settings },
];

/** Icons of the master data collections, for their empty states. */
export const PAGE_ICON: Record<CollectionName, LucideIcon> = {
  parties: Building,
  sites: MapPin,
  "settlement-units": Layers,
  memberships: Users,
  meters: Gauge,
  plants: Factory,
  "connector-accounts": Cable,
};
