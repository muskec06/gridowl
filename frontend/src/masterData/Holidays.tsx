// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { CalendarDays, ChevronLeft, ChevronRight, Pencil, Plus, Undo2 } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import { type DayType, type SpecialDay, useChangeDay, useHolidays } from "@/api/holidays";
import { Button, IconButton } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { Drawer } from "@/components/Drawer";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { explainError, RecordForm } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import type { MessageKey } from "@/i18n/en";
import { marketToday } from "@/lib/day";
import { formatDay } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

const TYPE: Record<DayType, MessageKey> = {
  normal: "day.normal",
  eve: "day.eve",
  first_day: "day.firstDay",
  religious: "day.religious",
  new_year: "day.newYear",
  fixed: "day.fixed",
  bridge: "day.bridge",
};

function DayForm({ day, onClose }: { day: SpecialDay | null; onClose: () => void }) {
  const { t } = usePreferences();
  const toast = useToast();
  const change = useChangeDay();
  return (
    <RecordForm
      fields={[
        ...(day
          ? []
          : [{ name: "day", label: t("jobs.day"), type: "date" as const, required: true }]),
        {
          name: "type",
          label: t("holiday.type"),
          type: "select",
          required: true,
          options: Object.entries(TYPE).map(([value, key]) => ({ value, label: t(key) })),
        },
        { name: "name", label: t("md.name"), type: "text" },
      ]}
      initial={{ ...day }}
      pending={change.isPending}
      error={change.error}
      onCancel={onClose}
      onSubmit={({ day: picked, ...body }) =>
        change.mutate(
          { day: day?.day ?? String(picked), body },
          {
            onSuccess: () => {
              toast("ok", t("form.saved"));
              onClose();
            },
          },
        )
      }
    />
  );
}

/** Special days of a year; operators can correct single days. */
export function Holidays() {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const [year, setYear] = useState(Number(marketToday().slice(0, 4)));
  const [open, setOpen] = useState<SpecialDay | "new" | null>(null);
  const holidays = useHolidays(year);
  const restore = useChangeDay();
  const canEdit = useMe().data?.role !== "viewer";

  const columns: ColumnDef<SpecialDay, unknown>[] = [
    {
      id: "day",
      header: t("jobs.day"),
      accessorFn: (row) => formatDay(row.day, locale),
      sortingFn: (a, b) => a.original.day.localeCompare(b.original.day),
    },
    { id: "type", header: t("holiday.type"), accessorFn: (row) => t(TYPE[row.type]) },
    {
      id: "name",
      header: t("md.name"),
      accessorFn: (row) => row.name ?? (row.code ? t(`holiday.${row.code}` as MessageKey) : null),
    },
    {
      id: "changed",
      header: t("holiday.source"),
      accessorFn: (row) => t(row.changed ? "holiday.changed" : "holiday.builtIn"),
      cell: ({ row, getValue }) =>
        row.original.changed ? (
          <StatusBadge status="info">{String(getValue())}</StatusBadge>
        ) : (
          <span className="text-muted">{String(getValue())}</span>
        ),
    },
  ];
  if (canEdit) {
    columns.push({
      id: "actions",
      header: t("jobs.actions"),
      meta: { action: true },
      cell: ({ row: { original: row } }) => (
        <span className="-my-1.5 flex justify-end">
          {row.changed && (
            <IconButton
              icon={Undo2}
              label={t("holiday.restore")}
              disabled={restore.isPending}
              onClick={() =>
                restore.mutate(
                  { day: row.day, body: null },
                  { onError: (error) => toast("fail", explainError(error, t)) },
                )
              }
            />
          )}
          <IconButton icon={Pencil} label={t("form.edit")} onClick={() => setOpen(row)} />
        </span>
      ),
    });
  }

  let content = <SkeletonRows />;
  if (holidays.isError) content = <ErrorState onRetry={() => void holidays.refetch()} />;
  else if (holidays.data) {
    content = (
      <>
        {!holidays.data.complete && (
          <p className="flex items-center gap-2 border-b border-line px-4 py-3">
            <StatusBadge status="wait">{t("quality.partial")}</StatusBadge>
            {t("holiday.incomplete", { year })}
          </p>
        )}
        <DataTable
          name="holidays"
          rows={holidays.data.days}
          columns={columns}
          rowId={(row) => row.day}
          empty={
            <EmptyState icon={CalendarDays} title={t("md.empty")} text={t("md.emptyHint")} />
          }
        />
      </>
    );
  }
  return (
    <Card>
      <div className="flex min-h-14 items-center gap-2 border-b border-line px-4 py-2">
        <h2 className="text-base font-semibold">{t("holiday.title")}</h2>
        <IconButton
          icon={ChevronLeft}
          label={t("holiday.previousYear")}
          onClick={() => setYear(year - 1)}
        />
        <span className="font-medium tabular-nums">{year}</span>
        <IconButton
          icon={ChevronRight}
          label={t("holiday.nextYear")}
          onClick={() => setYear(year + 1)}
        />
        <span className="flex-1" />
        {canEdit && (
          <Button variant="primary" icon={Plus} onClick={() => setOpen("new")}>
            {t("holiday.add")}
          </Button>
        )}
      </div>
      {content}
      {open && (
        <Drawer
          title={open === "new" ? t("holiday.add") : formatDay(open.day, locale)}
          onClose={() => setOpen(null)}
        >
          <DayForm day={open === "new" ? null : open} onClose={() => setOpen(null)} />
        </Drawer>
      )}
    </Card>
  );
}
