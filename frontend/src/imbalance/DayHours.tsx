// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { type ImbalanceHour, useImbalanceHours } from "@/api/imbalance";
import { DataTable } from "@/components/DataTable";
import { ErrorState } from "@/components/ErrorState";
import { Signed } from "@/components/Signed";
import { SkeletonRows } from "@/components/Skeleton";
import { TimeSeriesChart } from "@/components/TimeSeriesChart";
import { formatDay, formatNumber, formatPeriod } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

const turned = (value: number | null, sign: number) => (value ? sign * value : value);

/** `up`: 1 for who withdraws, so that the table goes the way the chart does. */
function HourTable({ hours, up }: { hours: ImbalanceHour[]; up: number }) {
  const { t, locale } = usePreferences();
  const rows = hours.map((hour, i) => ({ ...hour, period: i + 1 }));
  type Row = (typeof rows)[number];
  const number = (
    id: string,
    header: string,
    value: (row: Row) => number | null,
    digits = 2,
    hidden = false,
  ): ColumnDef<Row, unknown> => ({
    id,
    header,
    meta: { numeric: true, hidden },
    accessorFn: value,
    cell: ({ getValue }) => formatNumber(getValue() as number | null, locale, digits),
  });
  const instructed = hours.some((hour) => hour.instructed_mwh !== 0);
  const columns: ColumnDef<Row, unknown>[] = [
    { id: "hour", header: t("forecast.hour"), accessorFn: (row) => formatPeriod(row.period) },
    number("matched", `${t("imbalance.matched")} (MWh)`, (row) => turned(row.matched_mwh, up), 1),
    number("metered", `${t("imbalance.metered")} (MWh)`, (row) => turned(row.metered_mwh, -up), 3),
    number(
      "instructed",
      `${t("imbalance.instructed")} (MWh)`,
      (row) => turned(row.instructed_mwh, -up),
      3,
      !instructed,
    ),
    {
      ...number("imbalance", `${t("nav.imbalance")} (MWh)`, (row) => row.imbalance_mwh),
      meta: { numeric: true, sign: t("word.imbalanceSign") },
      cell: ({ getValue }) => (
        <Signed kind="imbalance" digits={3} value={getValue() as number | null} />
      ),
    },
    number("ptf", "PTF", (row) => row.ptf),
    number("smf", "SMF", (row) => row.smf),
    {
      id: "direction",
      header: t("market.direction"),
      accessorFn: (row) => (row.direction ? t(`market.${row.direction}`) : "–"),
    },
    number("price", t("imbalance.priceShort"), (row) => row.price),
    {
      ...number("amount", t("imbalance.amountShort"), (row) => row.amount),
      meta: { numeric: true, sign: t("word.moneySign") },
      cell: ({ getValue }) => <Signed value={getValue() as number | null} />,
    },
    number("cost", t("imbalance.costShort"), (row) => row.cost),
  ];
  return (
    <DataTable
      name="imbalance-hours"
      rows={rows}
      columns={columns}
      rowId={(row) => row.hour}
      empty={null}
    />
  );
}

/** Traded against measured, hour by hour. */
export function DayHours({ partyId, day }: { partyId: number; day: string }) {
  const { t, locale } = usePreferences();
  const query = useImbalanceHours(partyId, day);
  let content = <SkeletonRows rows={8} />;
  if (query.isError) content = <ErrorState onRetry={() => void query.refetch()} />;
  else if (query.data) {
    const hours = query.data;
    // a purchase and a withdrawal go up in the chart; for a seller, the sale and the supply
    const net = hours.reduce((sum, hour) => sum - (hour.metered_mwh ?? 0), 0);
    const up = net < 0 ? -1 : 1;
    content = (
      <div className={query.isPlaceholderData ? "opacity-60" : ""}>
        {hours.some((hour) => hour.metered_mwh !== null) && (
          <TimeSeriesChart
            label={t("imbalance.metered")}
            provisionalLabel={t("imbalance.provisional")}
            unit="MWh"
            step="hour"
            digits={2}
            stepped
            points={hours.map((hour) => ({
              start: hour.hour,
              value: turned(hour.metered_mwh, -up),
              provisional: hour.provisional,
              note: hour.provisional ? t("imbalance.provisional") : undefined,
            }))}
            comparison={{
              label: t("imbalance.matched"),
              values: hours.map((hour) => turned(hour.matched_mwh, up)),
            }}
          />
        )}
        <div className="border-t border-line">
          <HourTable hours={hours} up={up} />
        </div>
      </div>
    );
  }
  return (
    <Card>
      <h2 className="border-b border-line px-4 py-3 font-medium">{formatDay(day, locale)}</h2>
      {content}
    </Card>
  );
}
