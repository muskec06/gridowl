// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { X } from "lucide-react";
import { type HourPair, type MonthKey, useMeterHours } from "@/api/settlement";
import { IconButton } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { TimeSeriesChart } from "@/components/TimeSeriesChart";
import { formatDateTime, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { difference } from "@/settlement/difference";
import { Card } from "@/shell/Page";

const isOpen = (pair: HourPair) =>
  pair.apart || (pair.own_mwh === null) !== (pair.approved_mwh === null);

function OpenHours({ pairs }: { pairs: HourPair[] }) {
  const { t, locale } = usePreferences();
  const number = (id: string, header: string, value: (row: HourPair) => number | null) =>
    ({
      id,
      header,
      meta: { numeric: true },
      accessorFn: value,
      cell: ({ getValue }) => formatNumber(getValue() as number | null, locale, 3),
    }) satisfies ColumnDef<HourPair, unknown>;
  const columns: ColumnDef<HourPair, unknown>[] = [
    {
      id: "hour",
      header: t("settle.hour"),
      accessorFn: (row) => row.hour,
      cell: ({ getValue }) => formatDateTime(getValue() as string, locale),
    },
    number("own", t("settle.own"), (row) => row.own_mwh),
    number("approved", t("settle.approved"), (row) => row.approved_mwh),
    number("difference", t("settle.difference"), (r) => difference(r.own_mwh, r.approved_mwh)),
    {
      id: "note",
      header: t("settle.note"),
      accessorFn: (row) => (row.filled ? t("settle.filled") : ""),
    },
  ];
  return (
    <DataTable
      name="settled-hours"
      rows={pairs.filter(isOpen)}
      columns={columns}
      rowId={(row) => row.hour}
      empty={<p className="p-4 text-muted">{t("settle.hoursSame")}</p>}
    />
  );
}

interface MeterHoursProps {
  at: MonthKey;
  meterId: number;
  name: string;
  onClose: () => void;
}

/** Both series of one meter, and the hours in which they part. */
export function MeterHours({ at, meterId, name, onClose }: MeterHoursProps) {
  const { t } = usePreferences();
  const query = useMeterHours(at, meterId);
  return (
    <Card>
      <div className="flex items-center border-b border-line px-4 py-2">
        <h2 className="flex-1 text-base font-semibold">{name}</h2>
        <IconButton icon={X} label={t("state.dismiss")} onClick={onClose} />
      </div>
      {query.isPending && <SkeletonRows rows={8} />}
      {query.isError && <ErrorState onRetry={() => void query.refetch()} />}
      {query.data && (
        <>
          <TimeSeriesChart
            label={t("settle.ownLine")}
            provisionalLabel={t("settle.filled")}
            unit="MWh"
            step="hour"
            stepped
            digits={3}
            comparison={{
              label: t("settle.approvedLine"),
              values: query.data.map((pair) => pair.approved_mwh),
            }}
            points={query.data.map((pair) => ({
              start: pair.hour,
              value: pair.own_mwh,
              provisional: pair.filled,
            }))}
          />
          <OpenHours pairs={query.data} />
        </>
      )}
    </Card>
  );
}
