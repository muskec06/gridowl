// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import type { MeterMonth, MeterState } from "@/api/settlement";
import { DataTable } from "@/components/DataTable";
import { type Status, StatusBadge } from "@/components/StatusBadge";
import { formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { difference, percent } from "@/settlement/difference";

const STATUS: Record<MeterState, Status> = {
  same: "ok",
  differs: "wait",
  empty: "fail",
  unread: "fail",
  unknown: "info",
  absent: "fail",
};

interface MeterTableProps {
  rows: MeterMonth[];
  onPick: (meterId: number) => void;
}

export function MeterTable({ rows, onPick }: MeterTableProps) {
  const { t, locale } = usePreferences();
  const number = (
    id: string,
    header: string,
    value: (row: MeterMonth) => number | null,
    digits: number,
    hidden = false,
  ): ColumnDef<MeterMonth, unknown> => ({
    id,
    header,
    meta: { numeric: true, hidden },
    accessorFn: value,
    cell: ({ getValue }) => formatNumber(getValue() as number | null, locale, digits),
  });
  const columns: ColumnDef<MeterMonth, unknown>[] = [
    {
      id: "meter",
      header: t("settle.meter"),
      accessorFn: (row) => row.name ?? row.code,
      cell: ({ row: { original: row }, getValue }) =>
        row.meter_id === null ? (
          (getValue() as string)
        ) : (
          <button
            type="button"
            className="text-left text-accent hover:underline"
            onClick={() => onPick(row.meter_id!)}
          >
            {getValue() as string}
          </button>
        ),
    },
    {
      id: "code",
      header: t("md.eic"),
      meta: { hidden: true },
      accessorFn: (row) => row.code ?? "",
    },
    {
      id: "state",
      header: t("settle.state"),
      accessorFn: (row) => t(`settle.${row.state}`),
      cell: ({ row: { original: row }, getValue }) => (
        <StatusBadge status={STATUS[row.state]}>{getValue() as string}</StatusBadge>
      ),
    },
    number("own", t("settle.own"), (row) => row.own_mwh, 3),
    number("approved", t("settle.approved"), (row) => row.approved_mwh, 3),
    number("difference", t("settle.difference"), (r) => difference(r.own_mwh, r.approved_mwh), 3),
    number("percent", "%", (row) => percent(row.own_mwh, row.approved_mwh), 2),
    number("apart", t("settle.hoursApart"), (row) => row.hours_apart, 0),
    number("notApproved", t("settle.hoursNotApproved"), (row) => row.hours_not_approved, 0),
    number("notRead", t("settle.hoursNotRead"), (row) => row.hours_not_read, 0),
    number("filled", t("settle.hoursFilled"), (row) => row.hours_filled, 0, true),
    number("settled", t("settle.settled"), (row) => row.settled_mwh, 3, true),
    number("previous", t("settle.previous"), (row) => row.previous_mwh, 3, true),
  ];
  return (
    <DataTable
      name="settlement"
      rows={rows}
      columns={columns}
      rowId={(row) => row.code ?? `meter-${row.meter_id}`}
      empty={null}
    />
  );
}
