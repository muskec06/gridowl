// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { ArrowLeft, CalendarClock, Pencil } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";
import { useMe } from "@/api/auth";
import { AVAILABILITY_DAYS, useAvailability, useOutages } from "@/api/generation";
import { type Plant, useCollection } from "@/api/masterData";
import { usePlantReadings, usePlantStatus } from "@/api/readings";
import { Button, LinkButton } from "@/components/Button";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { Outages } from "@/generation/Outages";
import { PlantFigures } from "@/generation/PlantFigures";
import { PlantIncome } from "@/generation/PlantIncome";
import { useDayLink } from "@/lib/day";
import { formatNumber } from "@/lib/format";
import { daysIn, stepFor, useDayRange } from "@/lib/range";
import { RecordDrawer } from "@/masterData/RecordDrawer";
import { Readings } from "@/meters/MeterReadings";
import { OutdatedAvailability } from "@/notices/OutdatedAvailability";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { usePreferences } from "@/preferences";
import { Page } from "@/shell/Page";

function PlantReadings({ plant }: { plant: Plant }) {
  const { t } = usePreferences();
  const [range, setRange] = useDayRange();
  const readings = usePlantReadings(plant.id, range, stepFor(range));
  const hours = useAvailability(plant.id, range, daysIn(range) <= AVAILABILITY_DAYS).data;
  const above = readings.data?.reduce((sum, bucket) => sum + bucket.above, 0) ?? 0;
  return (
    <>
      <Readings
        kind="generation"
        range={range}
        onRange={setRange}
        readings={readings}
        limit={hours && new Map(hours.map((hour) => [hour.start, hour.mw]))}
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
  const dayLink = useDayLink();
  const plants = useCollection("plants");
  const status = usePlantStatus();
  const basis = String(useOutages().dataUpdatedAt); // asks again after an outage was changed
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
        <Link to={dayLink("/generation")} className="inline-flex items-center gap-1 text-muted hover:text-ink">
          <ArrowLeft size={14} aria-hidden />
          {t("nav.generation")}
        </Link>
      }
      actions={
        <>
          <LinkButton icon={CalendarClock} to={dayLink(`/generation/${id}/plan`)}>
            {t("plan.plan")}
          </LinkButton>
          {canEdit && (
            <Button icon={Pencil} onClick={() => setEditing(true)}>
              {t("form.edit")}
            </Button>
          )}
        </>
      }
    >
      {status.isError && <ErrorState onRetry={() => void status.refetch()} />}
      {figures?.metered && <PlantFigures plant={plant} status={figures} />}
      {figures && !figures.metered && <p className="text-muted">{t("plant.noMeter")}</p>}
      {figures?.metered && <PlantIncome plant={plant} />}
      {plant.settlement_unit_id !== null && plant.schedule_notification && (
        <OutdatedAvailability plantId={id} unitId={plant.settlement_unit_id} basis={basis} />
      )}
      <Outages plant={plant} />
      <PlantReadings plant={plant} />
      {editing && (
        <RecordDrawer collection="plants" record={plant} onClose={() => setEditing(false)} />
      )}
    </Page>
  );
}
