// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { Plus, Scale, Trash2 } from "lucide-react";
import { useState } from "react";
import {
  type MarketParameter,
  type NewParameter,
  PARAMETERS,
  useChangeParameter,
  useMarketParameters,
} from "@/api/marketParameters";
import { Button, IconButton } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { Drawer } from "@/components/Drawer";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { explainError, RecordForm } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { formatDay, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

const isShare = (kind: string) =>
  /_way$|^tolerance_|^deviation_/.test(kind) && kind !== "deviation_floor";

function ParameterForm({ onClose }: { onClose: () => void }) {
  const { t } = usePreferences();
  const toast = useToast();
  const change = useChangeParameter();
  return (
    <RecordForm
      fields={[
        {
          name: "kind",
          label: t("parameter.kind"),
          type: "select",
          required: true,
          options: PARAMETERS.map((kind) => ({ value: kind, label: t(`parameter.${kind}`) })),
        },
        { name: "valid_from", label: t("parameter.from"), type: "date", required: true, hint: t("parameter.fromHint") },
        { name: "value", label: t("parameter.value"), type: "number", required: true, hint: t("parameter.valueHint") },
        { name: "source", label: t("parameter.source"), type: "text", required: true, hint: t("parameter.sourceHint") },
      ]}
      initial={{ kind: "day_ahead_max" }}
      pending={change.isPending}
      error={change.error}
      onCancel={onClose}
      onSubmit={(values) => {
        const row = values as unknown as NewParameter;
        const value = isShare(row.kind) ? row.value / 100 : row.value;
        change.mutate(
          { ...row, value },
          {
            onSuccess: () => {
              toast("ok", t("form.saved"));
              onClose();
            },
          },
        );
      }}
    />
  );
}

/** The regulator's numbers; the admins of the installation add one when a decision changes it. */
export function MarketParameters() {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const query = useMarketParameters();
  const change = useChangeParameter();

  const columns: ColumnDef<MarketParameter, unknown>[] = [
    { id: "kind", header: t("parameter.kind"), accessorFn: (row) => t(`parameter.${row.kind}`) },
    {
      id: "from",
      header: t("parameter.from"),
      accessorFn: (row) => formatDay(row.valid_from, locale),
      sortingFn: (a, b) => a.original.valid_from.localeCompare(b.original.valid_from),
    },
    {
      id: "value",
      header: t("parameter.value"),
      meta: { numeric: true },
      accessorKey: "value",
      cell: ({ row: { original: row } }) =>
        isShare(row.kind)
          ? `${formatNumber(row.value * 100, locale, 1)} %`
          : `${formatNumber(row.value, locale, 2)} ${t("parameter.unit")}`,
    },
    {
      id: "state",
      header: t("parameter.state"),
      accessorFn: (row) =>
        t(row.in_force ? "parameter.inForce" : row.upcoming ? "parameter.upcoming" : "parameter.past"),
      cell: ({ row, getValue }) =>
        row.original.in_force ? (
          <StatusBadge status="ok">{String(getValue())}</StatusBadge>
        ) : row.original.upcoming ? (
          <StatusBadge status="info">{String(getValue())}</StatusBadge>
        ) : (
          <span className="text-muted">{String(getValue())}</span>
        ),
    },
    {
      id: "source",
      header: t("parameter.source"),
      accessorFn: ({ id, source }) => {
        if (id !== null) return source;
        const known = source === "press" || source === "assumed";
        return `${known ? t(`parameter.source.${source}`) : source} · gridowl`;
      },
    },
    {
      id: "actions",
      header: t("jobs.actions"),
      meta: { action: true },
      cell: ({ row: { original: row } }) =>
        row.removable && (
          <span className="-my-1.5 flex justify-end">
            <IconButton
              icon={Trash2}
              label={t("parameter.remove")}
              disabled={change.isPending}
              onClick={() =>
                change.mutate(row.id!, {
                  onError: (error) => toast("fail", explainError(error, t)),
                })
              }
            />
          </span>
        ),
    },
  ];

  return (
    <Card>
      <div className="flex min-h-14 flex-wrap items-center gap-2 border-b border-line px-4 py-2">
        <h2 className="flex-1 text-base font-semibold">{t("parameter.title")}</h2>
        <Button variant="primary" icon={Plus} onClick={() => setOpen(true)}>
          {t("parameter.add")}
        </Button>
      </div>
      {query.data ? (
        <DataTable
          name="market-parameters"
          rows={query.data}
          columns={columns}
          rowId={(row) => `${row.kind}-${row.valid_from}`}
          empty={<EmptyState icon={Scale} title={t("md.empty")} text={t("md.emptyHint")} />}
        />
      ) : query.isError ? (
        <ErrorState onRetry={() => void query.refetch()} />
      ) : (
        <SkeletonRows rows={8} />
      )}
      <p className="border-t border-line px-4 py-3 text-xs text-muted">{t("parameter.hint")}</p>
      {open && (
        <Drawer title={t("parameter.add")} onClose={() => setOpen(false)}>
          <ParameterForm onClose={() => setOpen(false)} />
        </Drawer>
      )}
    </Card>
  );
}
