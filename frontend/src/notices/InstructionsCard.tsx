// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { TrendingDown, TrendingUp } from "lucide-react";
import type { Instructions } from "@/api/systemNotice";
import { DataTable } from "@/components/DataTable";
import { formatDateTime, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

type Row = Instructions["items"][number];

/** What the system operator told the unit to do. */
export function InstructionsCard({ found }: { found: Instructions }) {
  const { t, locale } = usePreferences();
  if (!found.connected && found.items.length === 0) return null;
  const columns: ColumnDef<Row, unknown>[] = [
    {
      id: "regulation",
      header: t("instruction.kind"),
      accessorFn: (row) => t(`instruction.${row.regulation}`),
      cell: ({ row: { original: row }, getValue }) => {
        const Icon = row.regulation === "up" ? TrendingUp : TrendingDown;
        return (
          <span className="inline-flex items-center gap-1.5">
            <Icon size={14} aria-hidden />
            {getValue() as string}
          </span>
        );
      },
    },
    {
      id: "start",
      header: t("instruction.start"),
      accessorFn: (row) => row.start_at,
      cell: ({ getValue }) => formatDateTime(getValue() as string, locale),
    },
    {
      id: "end",
      header: t("instruction.end"),
      accessorFn: (row) => row.end_at,
      cell: ({ getValue }) => formatDateTime(getValue() as string, locale),
    },
    {
      id: "megawatts",
      header: "MW",
      meta: { numeric: true },
      accessorFn: (row) => row.megawatts,
      cell: ({ getValue }) => formatNumber(getValue() as number, locale, 1),
    },
    { id: "number", header: t("instruction.number"), accessorFn: (row) => row.number },
  ];
  return (
    <Card>
      <h2 className="border-b border-line px-4 py-3 text-base font-semibold">
        {t("instruction.card")}
      </h2>
      {found.items.length === 0 ? (
        <p className="p-4 text-muted">{t("instruction.none")}</p>
      ) : (
        <DataTable
          name="instructions"
          rows={found.items}
          columns={columns}
          rowId={(row) => row.number}
          empty={null}
        />
      )}
      {found.items.length > 0 && found.plants > 1 && (
        <p className="border-t border-line px-4 py-3 text-muted">{t("instruction.shared")}</p>
      )}
    </Card>
  );
}
