// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { type DeviationDay, type DeviationHour, useDeviation } from "@/api/imbalance";
import { DataTable } from "@/components/DataTable";
import { ErrorState } from "@/components/ErrorState";
import { Signed } from "@/components/Signed";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { toClock } from "@/lib/day";
import { formatDay, formatNumber, formatPeriod } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

function Outside({ row }: { row: DeviationDay }) {
  const { t, locale } = usePreferences();
  // the way of the unit is positive, as in the tables above
  const up = row.direction === "consumption" ? -1 : 1;
  const number = (
    id: string,
    header: string,
    value: (hour: DeviationHour) => number | null,
    hidden = false,
  ): ColumnDef<DeviationHour, unknown> => ({
    id,
    header: `${header} (MWh)`,
    meta: { numeric: true, hidden },
    accessorFn: value,
    cell: ({ getValue }) => formatNumber(getValue() as number | null, locale, 3),
  });
  const columns: ColumnDef<DeviationHour, unknown>[] = [
    { id: "hour", header: t("forecast.hour"), accessorFn: (hour) => formatPeriod(Number(toClock(hour.hour).slice(11, 13)) + 1) },
    number("planned", t("deviation.planned"), (hour) => up * hour.planned_mwh),
    number(
      "instructed",
      t("imbalance.instructed"),
      (hour) => up * hour.instructed_mwh,
      row.outside.every((hour) => hour.instructed_mwh === 0),
    ),
    number("metered", t("imbalance.metered"), (hour) => up * hour.metered_mwh),
    number("tolerated", t("deviation.tolerated"), (hour) => hour.tolerated_mwh),
    number("outside", t("deviation.outside"), (hour) => hour.outside_mwh),
    {
      id: "amount",
      header: "KÜPST (TRY)",
      meta: { numeric: true, sign: t("word.moneySign") },
      accessorFn: (hour) => hour.amount,
      cell: ({ getValue }) => <Signed value={getValue() as number | null} />,
    },
  ];
  return (
    <DataTable
      name={`deviation-${row.unit_id}`}
      rows={row.outside}
      columns={columns}
      rowId={(hour) => hour.hour}
      empty={null}
      toolbar={false}
    />
  );
}

/** What the units of a participant pay for leaving their schedule; nothing where none does. */
export function Deviation({ partyId, day }: { partyId: number; day: string }) {
  const { t, locale } = usePreferences();
  const query = useDeviation(partyId, day);
  if (query.isPending || query.isError) {
    return (
      <Card>
        {query.isError ? (
          <ErrorState onRetry={() => void query.refetch()} />
        ) : (
          <SkeletonRows rows={3} />
        )}
      </Card>
    );
  }
  const units = [...new Set(query.data.map((row) => row.unit_id))];
  if (units.length === 0) return null;
  return (
    <Card>
      <div className="border-b border-line px-4 py-3">
        <h2 className="text-base font-semibold">{t("deviation.title")}</h2>
        <p className="text-muted">{t("deviation.hint")}</p>
      </div>
      {units.map((unit) => {
        const days = query.data.filter((row) => row.unit_id === unit);
        const hours = days.reduce((sum, row) => sum + row.outside_hours, 0);
        const priced = days.every((row) => row.amount !== null);
        const amount = priced ? days.reduce((sum, row) => sum + row.amount!, 0) : null;
        const now = days.find((row) => row.day === day);
        return (
          <section key={unit} className="border-b border-line last:border-0">
            <div className="flex flex-wrap items-center gap-x-6 gap-y-1 px-4 py-3">
              <h3 className="font-medium">{days[0]!.unit}</h3>
              <span className="tabular-nums">
                {t("deviation.month", { count: hours })} <Signed value={amount} unit="TRY" />
              </span>
              {now?.planned && !now.at_tpys && (
                <StatusBadge status="wait">{t("deviation.approvedOnly")}</StatusBadge>
              )}
            </div>
            {now && (
              <p className="px-4 pb-3 text-muted">
                {formatDay(now.day, locale)}:{" "}
                {!now.planned
                  ? t("deviation.noPlan")
                  : now.hours === 0
                    ? t("deviation.noReading")
                    : now.outside_hours === 0
                      ? t("deviation.inside", { count: now.hours })
                      : t("deviation.left", { count: now.outside_hours, all: now.hours })}
              </p>
            )}
            {now && now.outside.length > 0 && (
              <div className="border-t border-line">
                <Outside row={now} />
              </div>
            )}
          </section>
        );
      })}
    </Card>
  );
}
