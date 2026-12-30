// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Plant } from "@/api/masterData";
import { useIncome } from "@/api/market";
import { ErrorState } from "@/components/ErrorState";
import { StatCard } from "@/components/StatCard";
import { addDays, marketToday, useDeliveryDay } from "@/lib/day";
import { formatDay, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";

/** What a day's energy is worth at PTF: the chosen day, or yesterday while that day is to come. */
export function PlantIncome({ plant }: { plant: Plant }) {
  const { t, locale } = usePreferences();
  const [chosen] = useDeliveryDay();
  const today = marketToday();
  const day = chosen > today ? addDays(today, -1) : chosen;
  const query = useIncome(plant.id, day);
  if (query.isError) return <ErrorState onRetry={() => void query.refetch()} />;
  const data = query.data;
  const loading = query.isPending || query.isPlaceholderData;
  const own = data?.mwh && data.income !== null ? data.income / data.mwh : null;
  return (
    <section aria-label={t("income.title")} className="flex flex-col gap-2">
      <h2 className="text-base font-semibold">
        {t("income.title")}
        <span className="ml-2 text-sm font-normal text-muted">{formatDay(day, locale)}</span>
      </h2>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          loading={loading}
          label={t("income.income")}
          value={formatNumber(data?.income, locale, 0)}
          unit="TRY"
          note={t(data?.stand_ins ? "income.standIns" : "income.note")}
        />
        <StatCard
          loading={loading}
          label={t("income.energy")}
          value={formatNumber(data?.mwh, locale, 1)}
          unit="MWh"
          note={t("income.hours", { hours: data?.hours ?? 0 })}
        />
        <StatCard
          loading={loading}
          label={t("income.own")}
          value={formatNumber(own, locale)}
          unit="TRY/MWh"
        />
        <StatCard
          loading={loading}
          label={t("market.dayMean", { name: "PTF" })}
          value={formatNumber(data?.mean_ptf, locale)}
          unit="TRY/MWh"
        />
      </div>
    </section>
  );
}
