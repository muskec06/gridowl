// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { TrendingUp } from "lucide-react";
import { type ForecastDay, type ForecastRun, useForecastDay } from "@/api/forecast";
import { DataTable } from "@/components/DataTable";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { StatCard } from "@/components/StatCard";
import { StatusBadge } from "@/components/StatusBadge";
import { TimeSeriesChart } from "@/components/TimeSeriesChart";
import type { MessageKey } from "@/i18n/en";
import { formatMoment, formatNumber, formatPeriod } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

interface Row {
  period: number;
  hour: string;
  forecast: number | null;
  actual: number | null;
  provisional: boolean;
  /** Forecast minus actual in percent of the actual. */
  error: number | null;
  temperature: number | null;
}

export function toRows({ run, hours }: ForecastDay): Row[] {
  const said = new Map(run?.values.map((value) => [value.hour, value.mwh]));
  return hours.map(({ hour, actual_mwh: actual, provisional, temperature }, i) => {
    const forecast = said.get(hour) ?? null;
    const comparable = forecast !== null && actual !== null && actual > 0 && !provisional;
    const error = comparable ? ((forecast - actual) / actual) * 100 : null;
    return { period: i + 1, hour, forecast, actual, provisional, error, temperature };
  });
}

const sum = (values: (number | null)[]) => values.reduce<number>((all, v) => all + (v ?? 0), 0);

function Cards({ run, rows }: { run: ForecastRun; rows: Row[] }) {
  const { t, locale } = usePreferences();
  const errors = rows.flatMap((row) => (row.error === null ? [] : [Math.abs(row.error)]));
  const percent = new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 1 });
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      <StatCard
        label={t("forecast.total")}
        value={formatNumber(sum(rows.map((row) => row.forecast)), locale, 2)}
        unit="MWh"
        note={t("forecast.correction", { factor: formatNumber(run.correction, locale, 3) })}
      />
      <StatCard
        label={t("forecast.dayError")}
        value={errors.length ? formatNumber(sum(errors) / errors.length, locale, 1) : "–"}
        unit={errors.length ? "%" : undefined}
        note={t("forecast.hoursMeasured", { hours: errors.length })}
      />
      <StatCard
        label={t("forecast.issuedAt")}
        value={formatMoment(run.issued_at, locale)}
        note={
          run.model_version === null
            ? t("forecast.weekMean")
            : t("forecast.modelVersion", { version: run.model_version })
        }
      />
      <StatCard
        label={t("forecast.knownUntil")}
        value={formatMoment(run.known_until, locale)}
        note={t("forecast.filledShare", { share: percent.format(run.filled_share) })}
      />
    </div>
  );
}

function HourTable({ rows }: { rows: Row[] }) {
  const { t, locale } = usePreferences();
  const number = (
    id: "forecast" | "actual" | "error" | "temperature",
    header: string,
    digits: number,
  ): ColumnDef<Row, unknown> => ({
    id,
    header,
    meta: { numeric: true },
    accessorFn: (row) => row[id],
    cell: ({ getValue }) => formatNumber(getValue() as number | null, locale, digits),
  });
  const columns: ColumnDef<Row, unknown>[] = [
    {
      id: "hour",
      header: t("forecast.hour"),
      accessorFn: (row) => formatPeriod(row.period),
    },
    number("forecast", `${t("nav.forecast")} (MWh)`, 3),
    {
      ...number("actual", `${t("forecast.actual")} (MWh)`, 3),
      cell: ({ row: { original: row } }) => (
        <span className={row.provisional ? "text-wait" : ""}>
          {formatNumber(row.actual, locale, 3)}
          {row.provisional && ` (${t("quality.filled")})`}
        </span>
      ),
    },
    number("error", `${t("forecast.difference")} (%)`, 1),
    number("temperature", `${t("forecast.temperature")} (°C)`, 1),
  ];
  return (
    <DataTable
      name="forecast"
      rows={rows}
      columns={columns}
      rowId={(row) => row.hour}
      empty={null}
    />
  );
}

/** The newest forecast of a delivery day beside the readings, with the temperature below. */
export function DayForecast({ unit, day }: { unit: number; day: string }) {
  const { t } = usePreferences();
  const query = useForecastDay(unit, day);
  if (query.isError) {
    return (
      <Card>
        <ErrorState onRetry={() => void query.refetch()} />
      </Card>
    );
  }
  if (!query.data) {
    return (
      <Card>
        <SkeletonRows rows={8} />
      </Card>
    );
  }
  const { run } = query.data;
  const rows = toRows(query.data);
  if (!run) {
    return (
      <Card>
        <EmptyState
          icon={TrendingUp}
          title={t("page.forecast.empty")}
          text={t(query.data.can_issue ? "forecast.emptyAhead" : "forecast.emptyPast")}
        />
      </Card>
    );
  }
  const measured = rows.some((row) => row.actual !== null);
  return (
    <div className={`flex flex-col gap-4 ${query.isPlaceholderData ? "opacity-60" : ""}`}>
      {run.reason && (
        <p className="flex items-center gap-2 rounded border border-line bg-surface px-4 py-3">
          <StatusBadge status="wait">{t("forecast.weekMean")}</StatusBadge>
          {t(`forecast.because.${run.reason}` as MessageKey)}
        </p>
      )}
      <Cards run={run} rows={rows} />
      <Card>
        <TimeSeriesChart
          label={t("nav.forecast")}
          provisionalLabel=""
          unit="MWh"
          step="hour"
          points={rows.map((row) => ({
            start: row.hour,
            value: row.forecast,
            provisional: false,
            note: row.provisional ? `${t("forecast.actual")}: ${t("quality.filled")}` : undefined,
          }))}
          comparison={
            measured
              ? { label: t("forecast.actual"), values: rows.map((row) => row.actual) }
              : undefined
          }
        />
        <TimeSeriesChart
          low
          label={t("forecast.temperature")}
          provisionalLabel=""
          unit="°C"
          digits={1}
          step="hour"
          points={rows.map((row) => ({
            start: row.hour,
            value: row.temperature,
            provisional: false,
          }))}
        />
        <div className="border-t border-line">
          <HourTable rows={rows} />
        </div>
      </Card>
    </div>
  );
}
