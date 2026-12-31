// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import type { Invoice } from "@/api/payments";
import { DataTable } from "@/components/DataTable";
import { Signed } from "@/components/Signed";
import { type Status, StatusBadge } from "@/components/StatusBadge";
import { marketToday } from "@/lib/day";
import { formatDate, formatMonth } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { type InvoiceState, stateOf } from "./state";

const STATUS: Record<InvoiceState, Status> = {
  paid: "ok",
  receivable: "info",
  open: "info",
  soon: "wait",
  late: "fail",
};

interface InvoiceTableProps {
  rows: Invoice[];
  parties: Record<string, string>;
  onPick: (id: number) => void;
}

export function InvoiceTable({ rows, parties, onPick }: InvoiceTableProps) {
  const { t, locale } = usePreferences();
  const today = marketToday();
  const day = (id: string, header: string, value: (row: Invoice) => string) => ({
    id,
    header,
    accessorFn: value,
    cell: ({ getValue }: { getValue: () => unknown }) => formatDate(getValue() as string, locale),
  });
  const several = new Set(rows.map((row) => row.party_id)).size > 1;
  const columns: ColumnDef<Invoice, unknown>[] = [
    {
      id: "number",
      header: t("payments.number"),
      accessorFn: (row) => row.number,
      cell: ({ row: { original: row } }) => (
        <button
          type="button"
          className="text-left text-accent hover:underline"
          onClick={() => onPick(row.id)}
        >
          {row.number}
        </button>
      ),
    },
    {
      id: "party",
      header: t("imbalance.participant"),
      meta: { hidden: !several },
      accessorFn: (row) => parties[row.party_id] ?? "",
    },
    {
      id: "period",
      header: t("payments.period"),
      accessorFn: (row) => row.period,
      cell: ({ row: { original: row } }) => {
        const [year, month] = row.period.split("-").map(Number) as [number, number];
        const name = formatMonth(year, month, locale);
        return row.version === row.period ? name : `${name} · ${t("payments.correction")}`;
      },
    },
    day("issued", t("payments.issued"), (row) => row.issued_on),
    day("due", t("payments.due"), (row) => row.due_on),
    {
      id: "total",
      header: t("payments.total"),
      meta: { numeric: true, sign: t("word.moneySign") },
      accessorFn: (row) => row.total,
      cell: ({ getValue }) => <Signed value={getValue() as number} />,
    },
    {
      id: "state",
      header: t("settle.state"),
      accessorFn: (row) => t(`payments.state.${stateOf(row, today)}`),
      cell: ({ row: { original: row }, getValue }) => (
        <StatusBadge status={STATUS[stateOf(row, today)]}>{getValue() as string}</StatusBadge>
      ),
    },
  ];
  return (
    <DataTable
      name="invoices"
      rows={rows}
      columns={columns}
      rowId={(row) => String(row.id)}
      empty={null}
    />
  );
}
