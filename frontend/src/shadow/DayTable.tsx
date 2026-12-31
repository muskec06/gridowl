// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import type { ShadowDay } from "@/api/shadow";
import { DataTable } from "@/components/DataTable";
import { type Status, StatusBadge } from "@/components/StatusBadge";
import { formatDay, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Saved } from "./Saved";

/** What stands for gridowl's offer, or what is missing for a comparison. */
function useBasis(): (row: ShadowDay) => { status: Status; text: string } {
  const { t } = usePreferences();
  return (row) => {
    if (!row.given) return { status: "info", text: t("shadow.noGiven") };
    if (!row.source) return { status: "info", text: t("shadow.noOurs") };
    if (row.compared === 0) return { status: "wait", text: t("shadow.waiting") };
    const text = t(`shadow.${row.source}`);
    if (row.provisional) return { status: "wait", text: `${text}, ${t("shadow.provisional")}` };
    return { status: "ok", text };
  };
}

export function DayTable({ rows, onPick }: { rows: ShadowDay[]; onPick: (d: string) => void }) {
  const { t, locale } = usePreferences();
  const basis = useBasis();
  const number = (
    id: string,
    header: string,
    value: (row: ShadowDay) => number | null,
    digits = 2,
  ): ColumnDef<ShadowDay, unknown> => ({
    id,
    header,
    meta: { numeric: true },
    accessorFn: (row) => (row.compared > 0 ? value(row) : null),
    cell: ({ getValue }) => formatNumber(getValue() as number | null, locale, digits),
  });
  const columns: ColumnDef<ShadowDay, unknown>[] = [
    {
      id: "day",
      header: t("shadow.day"),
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
    number("hours", t("shadow.hours"), (row) => row.compared, 0),
    number("metered", `${t("shadow.metered")} (MWh)`, (row) => row.metered_mwh),
    number("errorGiven", t("shadow.errorGiven"), (row) => row.given_side.error_mwh),
    number("errorOurs", t("shadow.errorOurs"), (row) => row.ours_side.error_mwh),
    number("costGiven", t("shadow.costGiven"), (row) => row.given_side.cost),
    number("costOurs", t("shadow.costOurs"), (row) => row.ours_side.cost),
    {
      ...number("saved", t("shadow.savedShort"), (row) => row.saved),
      meta: { numeric: true, sign: t("shadow.sign") },
      cell: ({ getValue }) => <Saved value={getValue() as number | null} />,
    },
    {
      id: "basis",
      header: t("shadow.basis"),
      accessorFn: (row) => basis(row).text,
      cell: ({ row: { original: row } }) => {
        const { status, text } = basis(row);
        return <StatusBadge status={status}>{text}</StatusBadge>;
      },
    },
  ];
  return (
    <DataTable
      name="shadow"
      rows={rows}
      columns={columns}
      rowId={(row) => row.day}
      empty={null}
    />
  );
}
