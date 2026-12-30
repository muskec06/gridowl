// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Plant } from "@/api/masterData";
import type { PlantStatus } from "@/api/readings";
import { StatCard } from "@/components/StatCard";
import { formatMoment, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";

/** Last reading, today, this month and the capacity factor beside that of a year ago. */
export function PlantFigures({ plant, status }: { plant: Plant; status: PlantStatus }) {
  const { t, locale } = usePreferences();
  const percent = (share: number | null) =>
    `${formatNumber(share === null ? null : share * 100, locale, 1)} %`;
  const load = status.last_mwh === null ? null : status.last_mwh / plant.installed_mw;
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      <StatCard
        label={t("plant.last")}
        value={formatNumber(status.last_mwh, locale, 2)}
        unit="MW"
        note={
          status.last_hour
            ? t("plant.lastNote", {
                time: formatMoment(status.last_hour, locale),
                percent: percent(load),
              })
            : t("readings.empty")
        }
      />
      <StatCard
        label={t("plant.today")}
        value={formatNumber(status.today_mwh, locale, 1)}
        unit="MWh"
      />
      <StatCard
        label={t("plant.month")}
        value={formatNumber(status.month_mwh, locale, 1)}
        unit="MWh"
        note={status.stand_ins ? t("plant.standIns") : undefined}
      />
      <StatCard
        label={t("plant.factor")}
        value={formatNumber(status.factor === null ? null : status.factor * 100, locale, 1)}
        unit="%"
        note={
          status.year_ago === null
            ? t("plant.noYearAgo")
            : t("plant.yearAgo", { percent: percent(status.year_ago) })
        }
      />
    </div>
  );
}
