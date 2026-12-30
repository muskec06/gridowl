// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import type { Site } from "@/api/masterData";
import { type SiteWeather, useWeatherStatus } from "@/api/weather";
import type { MessageKey } from "@/i18n/en";
import { formatDateTime } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { CollectionCard } from "./CollectionCard";

/** Sites with how fresh their weather is. */
export function Sites() {
  const { t, locale } = usePreferences();
  const status = useWeatherStatus().data;
  const column = (
    field: "forecast_at" | "actual_until",
    label: MessageKey,
  ): ColumnDef<Site, unknown> => ({
    id: field,
    header: t(label),
    accessorFn: (site) => status?.find((row: SiteWeather) => row.site_id === site.id)?.[field],
    cell: ({ getValue }) => {
      const time = getValue() as string | null | undefined;
      return time ? formatDateTime(time, locale) : "–";
    },
  });
  return (
    <CollectionCard
      collection="sites"
      extra={[column("forecast_at", "weather.forecast"), column("actual_until", "weather.actual")]}
    />
  );
}
