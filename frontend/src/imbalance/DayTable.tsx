// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import type { ImbalanceDay } from "@/api/imbalance";
import { DataTable } from "@/components/DataTable";
import { Signed } from "@/components/Signed";
import { type Status, StatusBadge } from "@/components/StatusBadge";
import { formatDay, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";

/** What stands under the numbers of a day, worst first. */
function useBasis() {
  const { t } = usePreferences();
  return (row: ImbalanceDay): { status: Status; text: string } => {
    if (row.lacking.length > 0) {
      return { status: "fail", text: t("imbalance.lacking", { units: row.lacking.join(", ") }) };
    }
    if (row.hours === 0) return { status: "info", text: t("imbalance.waiting") };
    if (row.from_offers) return { status: "wait", text: t("imbalance.fromOffers") };
    if (row.provisional || row.hours < 23) {
      return { status: "wait", text: t("imbalance.provisional") };
    }
    if (row.approved_hours === row.hours) return { status: "ok", text: t("imbalance.approved") };
    return { status: "info", text: t("imbalance.own") };
  };
}

export function DayTable({ rows, onPick }: { rows: ImbalanceDay[]; onPick: (d: string) => void }) {
  const { t, locale } = usePreferences();
  const basis = useBasis();
  const number = (
    id: string,
    header: string,
    value: (row: ImbalanceDay) => number,
    digits = 2,
  ): ColumnDef<ImbalanceDay, unknown> => ({
    id,
    header,
    meta: { numeric: true },
    accessorFn: (row) => (row.hours > 0 ? value(row) : null),
    cell: ({ getValue }) => formatNumber(getValue() as number | null, locale, digits),
  });
  const columns: ColumnDef<ImbalanceDay, unknown>[] = [
    {
      id: "day",
      header: t("imbalance.day"),
      accessorFn: (row) => row.day,
      cell: ({ row: { original: row } }) => (
        <button
          type="button"
          className="text-left text-accent hover:underline"
          onClick={() => onPick(row.day)}
        >
          {formatDay(row.day, locale)}
        </button>
      ),
    },
    number("hours", t("imbalance.hours"), (row) => row.hours, 0),
    number("metered", `${t("imbalance.metered")} (MWh)`, (row) => row.metered_mwh),
    number("shortage", `${t("imbalance.shortage")} (MWh)`, (row) => row.shortage_mwh),
    number("surplus", `${t("imbalance.surplus")} (MWh)`, (row) => row.surplus_mwh),
    {
      ...number("amount", t("imbalance.amountShort"), (row) => row.amount),
      meta: { numeric: true, sign: t("word.moneySign") },
      cell: ({ getValue }) => <Signed value={getValue() as number | null} />,
    },
    number("cost", t("imbalance.costShort"), (row) => row.cost),
    {
      id: "basis",
      header: t("imbalance.basis"),
      accessorFn: (row) => basis(row).text,
      cell: ({ row: { original: row } }) => {
        const { status, text } = basis(row);
        return <StatusBadge status={status}>{text}</StatusBadge>;
      },
    },
  ];
  return (
    <DataTable
      name="imbalance"
      rows={rows}
      columns={columns}
      rowId={(row) => row.day}
      empty={null}
    />
  );
}
