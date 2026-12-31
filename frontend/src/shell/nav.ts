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
  GitCompareArrows,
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
  | "shadow"
  | "report"
  | "payments"
  | "jobs"
  | "settings";

export interface PageLink {
  key: PageKey;
  path: string;
  icon: LucideIcon;
}

export const GROUPS: { key: "daily" | "results" | "admin"; pages: PageLink[] }[] = [
  {
    key: "daily",
    pages: [
      { key: "today", path: "/", icon: CalendarCheck },
      { key: "meters", path: "/meters", icon: Gauge },
      { key: "forecast", path: "/forecast", icon: TrendingUp },
      { key: "offers", path: "/offers", icon: TableProperties },
      { key: "generation", path: "/generation", icon: Zap },
    ],
  },
  {
    key: "results",
    pages: [
      { key: "market", path: "/market", icon: ChartCandlestick },
      { key: "imbalance", path: "/imbalance", icon: Diff },
      { key: "shadow", path: "/shadow", icon: GitCompareArrows },
      { key: "settlement", path: "/settlement", icon: Scale },
      { key: "report", path: "/report", icon: FileChartColumn },
      { key: "payments", path: "/payments", icon: Receipt },
    ],
  },
  {
    key: "admin",
    pages: [
      { key: "jobs", path: "/jobs", icon: ListChecks },
      { key: "settings", path: "/settings", icon: Settings },
    ],
  },
];

export const PAGES = GROUPS.flatMap(({ pages }) => pages);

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
