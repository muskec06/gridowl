// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { type DayPair, useDayPairs } from "@/api/gateways";
import { useCollection } from "@/api/masterData";
import { DataTable } from "@/components/DataTable";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { formatDay, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

/** The energy a device counted beside OSOS, day by day. */
export function DayPairs() {
  const { t, locale } = usePreferences();
  const query = useDayPairs();
  const names = new Map((useCollection("meters").data ?? []).map(({ id, name }) => [id, name]));
  const number = (
    id: string,
    header: string,
    value: (row: DayPair) => number | null,
    digits: number,
  ): ColumnDef<DayPair, unknown> => ({
    id,
    header,
    meta: { numeric: true },
    accessorFn: value,
    cell: ({ getValue }) => formatNumber(getValue() as number | null, locale, digits),
  });
  const columns: ColumnDef<DayPair, unknown>[] = [
    {
      id: "day",
      header: t("field.day"),
      accessorFn: (row) => row.day,
      cell: ({ row: { original: row } }) => formatDay(row.day, locale),
    },
    { id: "meter", header: t("field.meter"), accessorFn: (row) => names.get(row.meter_id) ?? "–" },
    number("hours", t("field.hours"), (row) => row.hours, 0),
    number("field", t("field.counted"), (row) => row.field_mwh, 3),
    number("osos", "OSOS (MWh)", (row) => row.osos_mwh, 3),
    number("percent", t("field.difference"), (row) => row.percent, 2),
    {
      id: "state",
      header: t("field.state"),
      accessorFn: (row) => t(row.apart ? "field.apart" : "field.agrees"),
      cell: ({ row: { original: row }, getValue }) => (
        <StatusBadge status={row.apart ? "fail" : "ok"}>{getValue() as string}</StatusBadge>
      ),
    },
  ];
  let content = <SkeletonRows rows={4} />;
  if (query.isError) content = <ErrorState onRetry={() => void query.refetch()} />;
  else if (query.data) {
    content = (
      <DataTable
        name="field-days"
        rows={query.data.toReversed()}
        columns={columns}
        rowId={(row) => `${row.day}-${row.meter_id}`}
        toolbar={query.data.length > 14}
        empty={<p className="px-4 py-3 text-muted">{t("field.noPair")}</p>}
      />
    );
  }
  return (
    <Card>
      <div className="border-b border-line px-4 py-3">
        <h2 className="font-medium">{t("field.pairs")}</h2>
        <p className="text-xs text-muted">{t("field.pairsHint")}</p>
      </div>
      {content}
    </Card>
  );
}
