// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Download, FileChartColumn, Layers } from "lucide-react";
import { type ReactNode } from "react";
import { useSearchParams } from "react-router";
import { useImbalanceParticipants } from "@/api/imbalance";
import { type MonthReport, type Reason, useMonthReport, useReportFile } from "@/api/report";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { INPUT_CLASS } from "@/components/Field";
import { Signed } from "@/components/Signed";
import { SkeletonRows } from "@/components/Skeleton";
import { StatCard } from "@/components/StatCard";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { addDays, marketToday } from "@/lib/day";
import { formatDateTime, formatMonth, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { monthEnd, monthsBack } from "@/report/months";
import { DeviationLine, PartsTable, TotalsTable } from "@/report/Settled";
import { UnitTable } from "@/report/UnitTable";
import { Card, Page } from "@/shell/Page";

const Heading = ({ children }: { children: ReactNode }) => (
  <h2 className="border-b border-line px-4 py-3 font-medium">{children}</h2>
);

function Cards({ report }: { report: MonthReport }) {
  const { t, locale } = usePreferences();
  const { totals, cost, hours_expected: expected } = report;
  const known = totals.hours > 0;
  const money = (label: string, value: number, note: string) => (
    <StatCard
      label={`${label} (TRY)`}
      value={known ? <Signed value={value} digits={0} /> : "–"}
      note={note}
    />
  );
  const metered = Math.abs(totals.metered_mwh);
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      <StatCard
        label={t(totals.metered_mwh > 0 ? "report.generated" : "report.consumed")}
        value={formatNumber(known ? metered : null, locale)}
        unit={known ? "MWh" : undefined}
        note={t("report.counted", { hours: totals.hours, expected })}
      />
      {money(
        t("report.trade_amount"),
        totals.trade_amount,
        t("report.tradeNote", {
          bought: formatNumber(totals.bought_mwh, locale, 1),
          sold: formatNumber(totals.sold_mwh, locale, 1),
        }),
      )}
      {money(
        t("report.imbalance_amount"),
        totals.imbalance_amount,
        t("report.costNote", { cost: formatNumber(cost, locale, 0) }),
      )}
      {money(
        t("report.result"),
        totals.result,
        t("report.resultNote", {
          value: formatNumber(metered > 0 ? Math.abs(totals.result) / metered : null, locale),
        }),
      )}
    </div>
  );
}

/** Which numbers may still change, and why. */
function Reasons({ reasons }: { reasons: MonthReport["reasons"] }) {
  const { t } = usePreferences();
  const rows = Object.entries(reasons) as [Reason, number][];
  if (rows.length === 0) return <StatusBadge status="ok">{t("report.whole")}</StatusBadge>;
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
      <StatusBadge status="wait">{t("report.provisional")}</StatusBadge>
      {rows.map(([reason, count]) => (
        <span key={reason} className="text-muted">
          {t(`report.reason.${reason}`, { count })}
        </span>
      ))}
    </div>
  );
}

function Month({ partyId, period }: { partyId: number; period: string }) {
  const { t, locale } = usePreferences();
  const query = useMonthReport(partyId, period);
  if (query.isPending || query.isError) {
    return (
      <Card>
        {query.isError ? (
          <ErrorState onRetry={() => void query.refetch()} />
        ) : (
          <SkeletonRows rows={8} />
        )}
      </Card>
    );
  }
  const report = query.data;
  const { settled, totals } = report;
  if (report.units.every((unit) => unit.hours === 0) && !settled) {
    return (
      <Card>
        <EmptyState icon={FileChartColumn} title={t("report.none")} text={t("report.noneHint")} />
      </Card>
    );
  }
  return (
    <div className={`space-y-4 ${query.isPlaceholderData ? "opacity-60" : ""}`}>
      <Reasons reasons={report.reasons} />
      <Cards report={report} />
      <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Card>
          <Heading>{t("report.totals")}</Heading>
          <TotalsTable report={report} />
        </Card>
        <Card>
          <Heading>{t("report.parts")}</Heading>
          {settled ? (
            <>
              <PartsTable
                parts={settled.parts}
                gap={settled.totals.imbalance_amount - totals.imbalance_amount}
              />
              <p className="border-t border-line px-4 py-3 text-xs text-muted">
                {t("report.publishedAt", { at: formatDateTime(settled.published_at, locale) })}
              </p>
            </>
          ) : (
            <p className="px-4 py-3 text-muted">{t("report.notSettled")}</p>
          )}
        </Card>
      </div>
      {report.deviation && (
        <Card>
          <Heading>{t("deviation.title")}</Heading>
          <DeviationLine charge={report.deviation} />
        </Card>
      )}
      <Card>
        <Heading>{t("report.units")}</Heading>
        <UnitTable units={report.units} />
      </Card>
      <p className="text-xs text-muted">{t("report.limits")}</p>
    </div>
  );
}

export function ReportPage() {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const file = useReportFile();
  const months = monthsBack(addDays(marketToday(), -1), 13);
  const period = months.find((month) => month === params.get("month")) ?? months[0]!;
  const query = useImbalanceParticipants(monthEnd(period));
  const parties = query.data ?? [];
  const party = parties.find((row) => String(row.id) === params.get("party")) ?? parties[0];
  const choose = (key: string, value: string) =>
    setParams((current) => {
      current.set(key, value);
      return current;
    });
  let content = (
    <Card>
      <SkeletonRows rows={8} />
    </Card>
  );
  if (query.isError) {
    content = (
      <Card>
        <ErrorState onRetry={() => void query.refetch()} />
      </Card>
    );
  } else if (party) content = <Month partyId={party.id} period={period} />;
  else if (query.data) {
    content = (
      <Card>
        <EmptyState icon={Layers} title={t("forecast.noUnit")} text={t("imbalance.noUnitHint")} />
      </Card>
    );
  }
  return (
    <Page
      title={t("nav.report")}
      subtitle={party?.name}
      actions={
        <>
          {parties.length > 1 && (
            <select
              aria-label={t("imbalance.participant")}
              className={`${INPUT_CLASS} md:!w-auto`}
              value={party?.id}
              onChange={(event) => choose("party", event.target.value)}
            >
              {parties.map((row) => (
                <option key={row.id} value={row.id}>
                  {row.name}
                </option>
              ))}
            </select>
          )}
          <select
            aria-label={t("settle.month")}
            className={`${INPUT_CLASS} md:!w-auto`}
            value={period}
            onChange={(event) => choose("month", event.target.value)}
          >
            {months.map((month) => (
              <option key={month} value={month}>
                {formatMonth(Number(month.slice(0, 4)), Number(month.slice(5, 7)), locale)}
              </option>
            ))}
          </select>
          {party && (
            <Button
              icon={Download}
              disabled={file.isPending}
              onClick={() =>
                file.mutate(
                  { partyId: party.id, period },
                  { onError: () => toast("fail", t("state.errorText")) },
                )
              }
            >
              Excel
            </Button>
          )}
        </>
      }
    >
      {content}
    </Page>
  );
}
