// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { ListChecks, Scale, Settings } from "lucide-react";
import { useEffect, useRef } from "react";
import { Link, useSearchParams } from "react-router";
import { type MonthKey, type SettledMonth, useComparison, useSettledMonths } from "@/api/settlement";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { INPUT_CLASS } from "@/components/Field";
import { SkeletonRows } from "@/components/Skeleton";
import { StatCard } from "@/components/StatCard";
import { formatDateTime, formatMonth, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { openHours, percent, totals } from "@/settlement/difference";
import { MeterHours } from "@/settlement/MeterHours";
import { MeterTable } from "@/settlement/MeterTable";
import { Card, Page } from "@/shell/Page";

const keyOf = (month: SettledMonth) => `${month.period}.${month.party_id}`;

function useMonthName() {
  const { locale } = usePreferences();
  return (period: string) => {
    const [year, month] = period.split("-").map(Number) as [number, number];
    return formatMonth(year, month, locale);
  };
}

function Month({ at }: { at: MonthKey }) {
  const { t, locale } = usePreferences();
  const monthName = useMonthName();
  const [params, setParams] = useSearchParams();
  const query = useComparison(at);
  const hours = useRef<HTMLDivElement>(null);
  const meterId = Number(params.get("meter")) || null;
  useEffect(() => {
    if (meterId) hours.current?.scrollIntoView({ block: "nearest" });
  }, [meterId]);
  const pick = (id: number | null) =>
    setParams((current) => {
      if (id) current.set("meter", String(id));
      else current.delete("meter");
      return current;
    });

  if (query.isPending) return <SkeletonRows />;
  if (query.isError) return <ErrorState onRetry={() => void query.refetch()} />;
  const { versions, meters } = query.data;
  const latest = versions[0]!;
  const picked = meters.find((row) => row.meter_id !== null && row.meter_id === meterId);
  const kinds = (["consumption", "generation"] as const).filter((kind) =>
    meters.some((row) => row.kind === kind),
  );
  const open = meters.filter((row) => row.state !== "same");
  return (
    <div className={`space-y-4 ${query.isPlaceholderData ? "opacity-60" : ""}`}>
      <p className="text-muted">
        {t(latest.version === at.period ? "settle.first" : "settle.corrected", {
          month: monthName(latest.version),
          at: formatDateTime(latest.published_at, locale),
        })}{" "}
        {versions.length > 1 && t("settle.versions", { count: versions.length })}
      </p>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {kinds.map((kind) => {
          const sum = totals(meters.filter((row) => row.kind === kind));
          const any = sum.meters > 0;
          return (
            <StatCard
              key={kind}
              label={t(`settle.gap.${kind}`)}
              value={formatNumber(any ? sum.approved - sum.own : null, locale)}
              unit={any ? "MWh" : undefined}
              note={
                any
                  ? t("settle.gapNote", {
                      percent: formatNumber(
                        Math.abs(percent(sum.own, sum.approved) ?? 0),
                        locale,
                      ),
                      meters: sum.meters,
                    })
                  : t("settle.gapNone")
              }
            />
          );
        })}
        <StatCard
          label={t("settle.open")}
          value={`${open.length} / ${meters.length}`}
          note={t("settle.openNote")}
        />
        <StatCard
          label={t("settle.openHours")}
          value={formatNumber(
            meters.reduce((sum, row) => sum + openHours(row), 0),
            locale,
            0,
          )}
          note={t("settle.limit")}
        />
      </div>
      <Card>
        <MeterTable rows={meters} onPick={pick} />
      </Card>
      <div ref={hours}>
        {picked && (
          <MeterHours
            at={at}
            meterId={picked.meter_id!}
            name={picked.name ?? ""}
            onClose={() => pick(null)}
          />
        )}
      </div>
    </div>
  );
}

export function SettlementPage() {
  const { t } = usePreferences();
  const monthName = useMonthName();
  const [params, setParams] = useSearchParams();
  const query = useSettledMonths();
  if (query.isPending) return <SkeletonRows />;
  if (query.isError) return <ErrorState onRetry={() => void query.refetch()} />;
  const { connected, months } = query.data;
  const shown = months.find((month) => keyOf(month) === params.get("month")) ?? months[0];
  if (!shown) {
    return (
      <Page title={t("nav.settlement")}>
        <Card>
          <EmptyState
            icon={Scale}
            title={t(connected ? "settle.none" : "settle.notConnected")}
            text={t(connected ? "settle.noneHint" : "settle.notConnectedHint")}
            action={
              <Link
                to={connected ? "/jobs" : "/settings"}
                className="inline-flex items-center gap-1.5 text-accent hover:underline"
              >
                {connected ? (
                  <ListChecks size={16} aria-hidden />
                ) : (
                  <Settings size={16} aria-hidden />
                )}
                {t(connected ? "nav.jobs" : "nav.settings")}
              </Link>
            }
          />
        </Card>
      </Page>
    );
  }
  const several = new Set(months.map((month) => month.party_id)).size > 1;
  return (
    <Page
      title={t("nav.settlement")}
      subtitle={shown.party}
      actions={
        <select
          aria-label={t("settle.month")}
          className={INPUT_CLASS}
          value={keyOf(shown)}
          onChange={(event) =>
            setParams((current) => {
              current.set("month", event.target.value);
              return current;
            })
          }
        >
          {months.map((month) => (
            <option key={keyOf(month)} value={keyOf(month)}>
              {monthName(month.period)}
              {several && ` · ${month.party}`}
            </option>
          ))}
        </select>
      }
    >
      <Month at={{ party_id: shown.party_id, period: shown.period }} />
    </Page>
  );
}
