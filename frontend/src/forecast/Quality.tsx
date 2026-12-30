// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { ChartNoAxesColumn, FlaskConical, Layers } from "lucide-react";
import type { ReactNode } from "react";
import { useMe } from "@/api/auth";
import {
  type ForecastModel,
  type Method,
  useAccuracy,
  useActivate,
  useBacktests,
  useModels,
} from "@/api/forecast";
import { BarStrip } from "@/components/BarStrip";
import { Button } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { explainError } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import type { MessageKey } from "@/i18n/en";
import { formatDate, formatDay, formatDayMonth, formatNumber, formatPeriod } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

const DAYS = 30;

function Section({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
  return (
    <Card className="min-w-0">
      <div className="flex min-h-12 flex-wrap items-center gap-x-3 border-b border-line px-4 py-2">
        <h2 className="text-base font-semibold">{title}</h2>
        {note && <span className="text-muted">{note}</span>}
      </div>
      {children}
    </Card>
  );
}

/** Errors of the last days, by day and by hour of the day. */
export function AccuracyCard({ unit }: { unit: number }) {
  const { t, locale } = usePreferences();
  const query = useAccuracy(unit, DAYS);
  const percent = (value: number | null) =>
    value === null ? t("forecast.notSettled") : `${formatNumber(value, locale, 1)} %`;

  let content = <SkeletonRows rows={4} />;
  if (query.isError) content = <ErrorState onRetry={() => void query.refetch()} />;
  else if (query.data) {
    content = query.data.days.length ? (
      <div className="grid lg:grid-cols-2">
        <BarStrip
          caption={t("forecast.errorByDay")}
          bars={query.data.days.map(({ day, mape }) => ({
            name: formatDay(day, locale),
            short: formatDayMonth(day, locale),
            value: mape,
            text: percent(mape),
          }))}
        />
        <BarStrip
          caption={t("forecast.errorByHour")}
          bars={query.data.by_hour.map((mape, i) => ({
            name: formatPeriod(i + 1),
            short: formatPeriod(i + 1).slice(0, 5),
            value: mape,
            text: percent(mape),
          }))}
        />
      </div>
    ) : (
      <EmptyState
        icon={ChartNoAxesColumn}
        title={t("forecast.noErrors")}
        text={t("forecast.noErrorsHint")}
      />
    );
  }
  const note =
    query.data && query.data.mape !== null
      ? t("forecast.errorSummary", {
          mape: formatNumber(query.data.mape, locale, 1),
          bias: formatNumber(query.data.bias, locale, 1),
        })
      : undefined;
  return (
    <Section title={t("forecast.errors", { days: DAYS })} note={note}>
      {content}
    </Section>
  );
}

/** Trained models; an operator can go back to an older one. */
export function ModelsCard({ unit }: { unit: number }) {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const query = useModels();
  const activate = useActivate();
  const canEdit = useMe().data?.role !== "viewer";
  const error = (id: string, header: string, value: (m: ForecastModel) => number) => ({
    id,
    header,
    meta: { numeric: true },
    accessorFn: value,
    cell: ({ getValue }: { getValue: () => unknown }) =>
      `${formatNumber(getValue() as number, locale, 1)} %`,
  });
  const columns: ColumnDef<ForecastModel, unknown>[] = [
    { id: "version", header: t("forecast.version"), accessorFn: (model) => model.version },
    {
      id: "data",
      header: t("forecast.learnedFrom"),
      accessorFn: (m) => `${formatDate(m.first_day, locale)} – ${formatDate(m.last_day, locale)}`,
    },
    error("mape", t("forecast.testError"), (model) => model.metrics.mape),
    error("naive", t("forecast.naiveError"), (model) => model.metrics.naive_mape),
    {
      id: "state",
      header: t("forecast.state"),
      accessorFn: (model) => t(model.active ? "forecast.active" : "forecast.inactive"),
      cell: ({ row: { original: model } }) => {
        if (model.active) return <StatusBadge status="ok">{t("forecast.active")}</StatusBadge>;
        if (!canEdit) return t("forecast.inactive");
        return (
          <Button
            disabled={activate.isPending}
            onClick={() =>
              activate.mutate(model.id, {
                onSuccess: () => toast("ok", t("forecast.activated", { version: model.version })),
                onError: (problem) => toast("fail", explainError(problem, t)),
              })
            }
          >
            {t("forecast.activate")}
          </Button>
        );
      },
    },
  ];
  let content = <SkeletonRows rows={3} />;
  if (query.isError) content = <ErrorState onRetry={() => void query.refetch()} />;
  else if (query.data) {
    content = (
      <DataTable
        name="models"
        rows={query.data.filter((model) => model.settlement_unit_id === unit)}
        columns={columns}
        rowId={(model) => String(model.id)}
        empty={
          <EmptyState
            icon={Layers}
            title={t("forecast.noModel")}
            text={t("forecast.noModelHint")}
          />
        }
      />
    );
  }
  return <Section title={t("forecast.models")}>{content}</Section>;
}

const METHODS: Method[] = ["forecast", "uncorrected", "last_day", "last_week", "week_mean"];

/** The newest replay over past days against simple methods. */
export function BacktestCard({ unit }: { unit: number }) {
  const { t, locale } = usePreferences();
  const query = useBacktests(unit);
  const newest = query.data?.[0];
  let content = <SkeletonRows rows={3} />;
  if (query.isError) content = <ErrorState onRetry={() => void query.refetch()} />;
  else if (query.data && !newest) {
    content = (
      <EmptyState
        icon={FlaskConical}
        title={t("forecast.noBacktest")}
        text={t("forecast.noBacktestHint")}
      />
    );
  } else if (newest) {
    const { methods, improvement } = newest.results;
    const cell = "px-4 py-2 text-right tabular-nums";
    content = (
      <>
        <table className="w-full">
          <thead className="text-xs text-muted">
            <tr className="border-b border-line">
              <th className="px-4 py-2 text-left font-normal">{t("forecast.method")}</th>
              <th className={`${cell} font-normal`}>{t("forecast.hourlyError")}</th>
              <th className={`${cell} font-normal`}>{t("forecast.dailyError")}</th>
              <th className={`${cell} font-normal`}>{t("forecast.bias")}</th>
            </tr>
          </thead>
          <tbody>
            {METHODS.map((method) => {
              const found = methods[method];
              return (
                <tr
                  key={method}
                  className={`border-b border-line ${method === "forecast" ? "font-semibold" : ""}`}
                >
                  <th scope="row" className={`px-4 py-2 text-left ${method === "forecast" ? "" : "font-normal"}`}>
                    {t(`method.${method}` as MessageKey)}
                  </th>
                  {[found.mape, found.daily_mape, found.bias].map((value, i) => (
                    <td key={i} className={cell}>{`${formatNumber(value, locale, 1)} %`}</td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
        <p className="px-4 py-3 text-muted">
          {improvement > 0
            ? t("forecast.improvement", { percent: formatNumber(improvement, locale, 0) })
            : t("forecast.noImprovement")}
        </p>
      </>
    );
  }
  const note =
    newest && `${formatDate(newest.first_day, locale)} – ${formatDate(newest.last_day, locale)}`;
  return (
    <Section title={t("forecast.backtest")} note={note}>
      {content}
    </Section>
  );
}
