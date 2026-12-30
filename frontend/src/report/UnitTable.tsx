// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import type { UnitMonth } from "@/api/report";
import { DataTable } from "@/components/DataTable";
import { formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";

export function UnitTable({ units }: { units: UnitMonth[] }) {
  const { t, locale } = usePreferences();
  const number = (
    id: string,
    header: string,
    value: (row: UnitMonth) => number | null,
    digits = 2,
  ): ColumnDef<UnitMonth, unknown> => ({
    id,
    header,
    meta: { numeric: true },
    accessorFn: value,
    cell: ({ getValue }) => formatNumber(getValue() as number | null, locale, digits),
  });
  const columns: ColumnDef<UnitMonth, unknown>[] = [
    { id: "unit", header: t("md.unit"), accessorFn: (row) => row.name },
    {
      id: "direction",
      header: t("md.direction"),
      accessorFn: (row) => t(`md.${row.direction}`),
    },
    number("energy", t("report.energy"), (row) => row.metered_mwh),
    {
      id: "hours",
      header: t("report.hours"),
      meta: { numeric: true },
      accessorFn: (row) => row.hours,
      cell: ({ row: { original: row } }) => (
        <span className={row.hours < row.hours_expected ? "text-wait" : ""}>
          {`${row.hours} / ${row.hours_expected}`}
        </span>
      ),
    },
    number("offered", t("report.offered"), (row) => row.offered_mwh, 1),
    number("offeredDays", t("report.offeredDays"), (row) => row.offered_days, 0),
    number("mape", t("report.mape"), (row) => row.forecast_mape, 1),
    number("bias", t("report.bias"), (row) => row.forecast_bias, 1),
  ];
  return (
    <DataTable
      name="report-units"
      rows={units}
      columns={columns}
      rowId={(row) => row.name}
      empty={null}
      toolbar={false}
    />
  );
}
