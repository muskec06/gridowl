// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { ArrowLeft, Pencil } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";
import { useMe } from "@/api/auth";
import { type Plant, useCollection } from "@/api/masterData";
import { usePlantReadings, usePlantStatus } from "@/api/readings";
import { Button } from "@/components/Button";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { PlantFigures } from "@/generation/PlantFigures";
import { formatNumber } from "@/lib/format";
import { stepFor, useDayRange } from "@/lib/range";
import { RecordDrawer } from "@/masterData/RecordDrawer";
import { Readings } from "@/meters/MeterReadings";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { usePreferences } from "@/preferences";
import { Page } from "@/shell/Page";

function PlantReadings({ plant }: { plant: Plant }) {
  const { t } = usePreferences();
  const [range, setRange] = useDayRange();
  const readings = usePlantReadings(plant.id, range, stepFor(range));
  const above = readings.data?.reduce((hours, bucket) => hours + bucket.above, 0) ?? 0;
  return (
    <>
      <Readings
        kind="generation"
        range={range}
        onRange={setRange}
        readings={readings}
        limit={plant.installed_mw}
      />
      {above > 0 && (
        <p>
          <StatusBadge status="fail">{t("plant.above")}</StatusBadge>{" "}
          {t("plant.aboveCount", { hours: above })}
        </p>
      )}
    </>
  );
}

export function PlantPage() {
  const { t, locale } = usePreferences();
  const id = Number(useParams().id);
  const plants = useCollection("plants");
  const status = usePlantStatus();
  const canEdit = useMe().data?.role !== "viewer";
  const [editing, setEditing] = useState(false);

  if (plants.isPending) return <SkeletonRows />;
  if (plants.isError) return <ErrorState onRetry={() => void plants.refetch()} />;
  const plant = plants.data.find((p) => p.id === id);
  if (!plant) return <NotFoundPage />;
  const figures = status.data?.find((row) => row.plant_id === id);
  return (
    <Page
      title={plant.name}
      subtitle={`${t(`md.${plant.technology}`)} · ${formatNumber(plant.installed_mw, locale, 2)} MW`}
      back={
        <Link to="/generation" className="inline-flex items-center gap-1 text-muted hover:text-ink">
          <ArrowLeft size={14} aria-hidden />
          {t("nav.generation")}
        </Link>
      }
      actions={
        canEdit && (
          <Button icon={Pencil} onClick={() => setEditing(true)}>
            {t("form.edit")}
          </Button>
        )
      }
    >
      {status.isError && <ErrorState onRetry={() => void status.refetch()} />}
      {figures?.metered && <PlantFigures plant={plant} status={figures} />}
      {figures && !figures.metered && <p className="text-muted">{t("plant.noMeter")}</p>}
      <PlantReadings plant={plant} />
      {editing && (
        <RecordDrawer collection="plants" record={plant} onClose={() => setEditing(false)} />
      )}
    </Page>
  );
}
