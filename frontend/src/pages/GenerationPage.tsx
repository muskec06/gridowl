// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Droplets, Sun, Zap } from "lucide-react";
import { Link } from "react-router";
import { type Outage, useOutages } from "@/api/generation";
import { type Plant, useCollection } from "@/api/masterData";
import { type PlantStatus, usePlantStatus } from "@/api/readings";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { lowestNow } from "@/generation/outages";
import { PlantFigures } from "@/generation/PlantFigures";
import { useDayLink } from "@/lib/day";
import { formatMoment, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card, Page } from "@/shell/Page";

const ICON = { hydro: Droplets, solar: Sun } as const;

interface PlantCardProps {
  plant: Plant;
  status: PlantStatus;
  /** The one that is running and leaves the least power. */
  outage: Outage | undefined;
}

function PlantCard({ plant, status, outage }: PlantCardProps) {
  const { t, locale } = usePreferences();
  const dayLink = useDayLink();
  const Icon = ICON[plant.technology];
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3">
        <Icon size={18} aria-hidden className="text-muted" />
        <h2 className="text-base font-semibold">
          <Link to={dayLink(`/generation/${plant.id}`)} className="hover:underline">
            {plant.name}
          </Link>
        </h2>
        <span className="text-muted">
          {`${t(`md.${plant.technology}`)} · ${formatNumber(plant.installed_mw, locale, 2)} MW`}
        </span>
        <span className="flex-1" />
        {outage && (
          <StatusBadge status="wait">
            {t(outage.end_at ? "outage.nowUntil" : "outage.nowOpen", {
              mw: formatNumber(outage.available_mw, locale, 2),
              reason: t(`outage.${outage.reason}`),
              time: outage.end_at ? formatMoment(outage.end_at, locale) : "",
            })}
          </StatusBadge>
        )}
        {status.metered && (
          <StatusBadge status={status.late ? "wait" : "ok"}>
            {t(status.late ? "plant.late" : "plant.onTime")}
          </StatusBadge>
        )}
      </div>
      <div className="p-4">
        {status.metered ? (
          <PlantFigures plant={plant} status={status} />
        ) : (
          <p className="text-muted">{t("plant.noMeter")}</p>
        )}
      </div>
    </Card>
  );
}

export function GenerationPage() {
  const { t } = usePreferences();
  const plants = useCollection("plants");
  const status = usePlantStatus();
  const outages = useOutages();
  let content = (
    <Card>
      <SkeletonRows rows={6} />
    </Card>
  );
  if (plants.isError || status.isError || outages.isError) {
    const retry = () => void Promise.all([plants.refetch(), status.refetch(), outages.refetch()]);
    content = (
      <Card>
        <ErrorState onRetry={retry} />
      </Card>
    );
  } else if (plants.data?.length === 0) {
    content = (
      <Card>
        <EmptyState
          icon={Zap}
          title={t("page.generation.empty")}
          text={t("page.generation.hint")}
        />
      </Card>
    );
  } else if (plants.data && status.data && outages.data) {
    content = (
      <>
        {plants.data.map((plant) => {
          const found = status.data.find((row) => row.plant_id === plant.id);
          return (
            found && (
              <PlantCard
                key={plant.id}
                plant={plant}
                status={found}
                outage={lowestNow(outages.data, plant.id, outages.dataUpdatedAt)}
              />
            )
          );
        })}
      </>
    );
  }
  return <Page title={t("nav.generation")}>{content}</Page>;
}
