// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { Pencil, Plus, Wrench } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import { type Outage, useAvailability, useOutages, useSaveOutage } from "@/api/generation";
import type { Plant } from "@/api/masterData";
import { Button, IconButton } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { Drawer } from "@/components/Drawer";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { type FormField, RecordForm } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { type Status, StatusBadge } from "@/components/StatusBadge";
import { TimeSeriesChart } from "@/components/TimeSeriesChart";
import { useToast } from "@/components/Toast";
import { addDays, marketToday } from "@/lib/day";
import { formatDateTime, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";
import { type OutageState, sortOutages, stateOf } from "./outages";

const AHEAD_DAYS = 7;
const REASONS = ["maintenance", "fault", "water", "other"] as const;
const LOOK: Record<OutageState, Status> = {
  running: "wait",
  coming: "info",
  past: "ok",
  withdrawn: "info",
};

interface OutageDrawerProps {
  plant: Plant;
  /** null for a new one. */
  outage: Outage | null;
  onClose: () => void;
}

function OutageDrawer({ plant, outage, onClose }: OutageDrawerProps) {
  const { t } = usePreferences();
  const toast = useToast();
  const save = useSaveOutage();
  const [start] = useState(() => new Date().toISOString());
  const fields: FormField[] = [
    { name: "start_at", label: t("outage.start"), type: "datetime", required: true },
    { name: "end_at", label: t("outage.end"), type: "datetime", hint: t("outage.endHint") },
    {
      name: "available_mw",
      label: t("outage.available"),
      type: "number",
      required: true,
      hint: t("outage.availableHint"),
    },
    {
      name: "reason",
      label: t("outage.reason"),
      type: "select",
      required: true,
      options: REASONS.map((value) => ({ value, label: t(`outage.${value}`) })),
    },
    { name: "note", label: t("outage.note"), type: "text" },
  ];
  if (outage) {
    const hint = t("outage.withdrawnHint");
    fields.push({ name: "withdrawn", label: t("outage.withdrawn"), type: "check", hint });
  }
  const initial = outage ? { ...outage } : { start_at: start, available_mw: 0, reason: REASONS[0] };
  const submit = (values: Record<string, unknown>) =>
    save.mutate(
      { id: outage?.id ?? null, body: { ...values, plant_id: plant.id } },
      {
        onSuccess: () => {
          toast("ok", t("form.saved"));
          onClose();
        },
      },
    );
  return (
    <Drawer title={t(outage ? "form.edit" : "outage.add")} onClose={onClose}>
      <RecordForm
        fields={fields}
        initial={initial}
        pending={save.isPending}
        error={save.error}
        onCancel={onClose}
        onSubmit={submit}
      />
    </Drawer>
  );
}

function useOutageColumns(now: number): ColumnDef<Outage, unknown>[] {
  const { t, locale } = usePreferences();
  const time = (iso: string | null) => (iso ? formatDateTime(iso, locale) : t("outage.open"));
  return [
    {
      id: "state",
      header: t("outage.state"),
      accessorFn: (row) => t(`outage.${stateOf(row, now)}`),
      cell: ({ row, getValue }) => (
        <StatusBadge status={LOOK[stateOf(row.original, now)]}>{String(getValue())}</StatusBadge>
      ),
    },
    {
      id: "start",
      header: t("outage.start"),
      accessorFn: (row) => time(row.start_at),
      sortingFn: (a, b) => a.original.start_at.localeCompare(b.original.start_at),
    },
    {
      id: "end",
      header: t("outage.end"),
      accessorFn: (row) => time(row.end_at),
      sortingFn: (a, b) =>
        (a.original.end_at ?? "9").localeCompare(b.original.end_at ?? "9"),
    },
    {
      id: "available",
      header: t("outage.available"),
      meta: { numeric: true },
      accessorFn: (row) => row.available_mw,
      cell: ({ getValue }) => formatNumber(getValue() as number, locale, 2),
    },
    { id: "reason", header: t("outage.reason"), accessorFn: (row) => t(`outage.${row.reason}`) },
    { id: "note", header: t("outage.note"), accessorFn: (row) => row.note ?? "" },
  ];
}

/** What the plant can give in the next days, hour by hour. */
function Ahead({ plant }: { plant: Plant }) {
  const { t, locale } = usePreferences();
  const today = marketToday();
  const hours = useAvailability(plant.id, { from: today, to: addDays(today, AHEAD_DAYS - 1) });
  if (hours.isPending) return <SkeletonRows rows={3} />;
  if (hours.isError) return <ErrorState onRetry={() => void hours.refetch()} />;
  if (hours.data.every((hour) => hour.mw >= plant.installed_mw)) {
    const mw = formatNumber(plant.installed_mw, locale, 2);
    return <p className="p-4 text-muted">{t("outage.allAvailable", { days: AHEAD_DAYS, mw })}</p>;
  }
  return (
    <TimeSeriesChart
      low
      label={t("outage.availablePower")}
      provisionalLabel=""
      unit="MW"
      step="hour"
      digits={2}
      stepped
      limit={{ label: t("md.installed"), values: hours.data.map(() => plant.installed_mw) }}
      points={hours.data.map((hour) => ({ start: hour.start, value: hour.mw, provisional: false }))}
    />
  );
}

/** Availability of the next days and the records behind it. */
export function Outages({ plant }: { plant: Plant }) {
  const { t } = usePreferences();
  const canEdit = useMe().data?.role !== "viewer";
  const outages = useOutages();
  // undefined: closed; null: a new record
  const [editing, setEditing] = useState<Outage | null>();
  const now = outages.dataUpdatedAt;
  const columns = useOutageColumns(now);
  if (canEdit) {
    columns.push({
      id: "edit",
      header: "",
      meta: { action: true },
      cell: ({ row }) => (
        <span className="-my-1.5 flex justify-end">
          <IconButton
            icon={Pencil}
            label={t("form.edit")}
            onClick={() => setEditing(row.original)}
          />
        </span>
      ),
    });
  }
  let content = <SkeletonRows rows={3} />;
  if (outages.isError) content = <ErrorState onRetry={() => void outages.refetch()} />;
  else if (outages.data) {
    const own = outages.data.filter((outage) => outage.plant_id === plant.id);
    content = (
      <DataTable
        name="outages"
        rows={sortOutages(own, now)}
        columns={columns}
        rowId={(row) => String(row.id)}
        toolbar={false}
        empty={<EmptyState icon={Wrench} title={t("outage.none")} text={t("outage.noneHint")} />}
      />
    );
  }
  return (
    <Card>
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <h2 className="text-base font-semibold">{t("outage.title", { days: AHEAD_DAYS })}</h2>
        {canEdit && (
          <Button icon={Plus} onClick={() => setEditing(null)}>
            {t("outage.add")}
          </Button>
        )}
      </div>
      <Ahead plant={plant} />
      <div className="border-t border-line">{content}</div>
      {editing !== undefined && (
        <OutageDrawer plant={plant} outage={editing} onClose={() => setEditing(undefined)} />
      )}
    </Card>
  );
}
