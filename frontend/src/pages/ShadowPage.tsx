// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Download, GitCompareArrows, Layers, PencilLine } from "lucide-react";
import { useState } from "react";
import { useSearchParams } from "react-router";
import { useMe } from "@/api/auth";
import { useCollection } from "@/api/masterData";
import {
  type ShadowDay,
  type ShadowSide,
  useShadowFile,
  useShadowMonth,
} from "@/api/shadow";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { INPUT_CLASS } from "@/components/Field";
import { explainError } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { StatCard } from "@/components/StatCard";
import { TimeSeriesChart } from "@/components/TimeSeriesChart";
import { useToast } from "@/components/Toast";
import { addDays, marketToday } from "@/lib/day";
import { formatDay, formatMonth, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { monthsBack } from "@/report/months";
import { DayTable } from "@/shadow/DayTable";
import { GivenDrawer } from "@/shadow/GivenDrawer";
import { Saved } from "@/shadow/Saved";
import { mostDifferent, shadowSum } from "@/shadow/sums";
import { Card, Page } from "@/shell/Page";

function Cards({ rows }: { rows: ShadowDay[] }) {
  const { t, locale } = usePreferences();
  const sum = shadowSum(rows);
  const cost = (offer: string, side: ShadowSide) => (
    <StatCard
      label={t("shadow.costOf", { offer })}
      value={formatNumber(side.cost, locale, 0)}
      unit={side.cost === null ? undefined : "TRY"}
      note={t("shadow.errorNote", {
        mwh: formatNumber(side.error_mwh, locale, 1),
        percent: formatNumber(sum.metered > 0 ? (side.error_mwh / sum.metered) * 100 : null, locale, 1),
      })}
    />
  );
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      <StatCard
        label={`${t("shadow.saved")} (TRY)`}
        value={<Saved value={sum.saved} digits={0} />}
        note={t("shadow.better", { better: sum.better, count: sum.priced })}
      />
      {cost(t("shadow.given"), sum.given)}
      {cost(t("shadow.ours"), sum.ours)}
      <StatCard
        label={t("shadow.metered")}
        value={formatNumber(sum.metered, locale)}
        unit="MWh"
        note={t("shadow.savedNote", { days: sum.days, hours: sum.hours })}
      />
    </div>
  );
}

/** The energy of a day between the two offers. */
function DayChart({ row }: { row: ShadowDay }) {
  const { t, locale } = usePreferences();
  return (
    <Card>
      <h2 className="border-b border-line px-4 py-3 font-medium">{formatDay(row.day, locale)}</h2>
      <TimeSeriesChart
        label={t("shadow.metered")}
        provisionalLabel={t("shadow.provisional")}
        unit="MWh"
        step="hour"
        digits={2}
        stepped
        points={row.hours.map((hour) => ({
          start: hour.hour,
          value: hour.metered_mwh,
          provisional: hour.provisional,
          note: hour.provisional ? t("shadow.provisional") : undefined,
        }))}
        comparison={{ label: t("shadow.ours"), values: row.hours.map((hour) => hour.ours_mwh) }}
        limit={
          row.given
            ? { label: t("shadow.given"), values: row.hours.map((hour) => hour.given_mwh) }
            : undefined
        }
      />
    </Card>
  );
}

function Most({ rows, onPick }: { rows: ShadowDay[]; onPick: (day: string) => void }) {
  const { t, locale } = usePreferences();
  const most = mostDifferent(rows);
  if (most.length === 0) return null;
  return (
    <Card>
      <h2 className="border-b border-line px-4 py-3 font-medium">{t("shadow.most")} (TRY)</h2>
      <ul className="divide-y divide-line">
        {most.map((row) => (
          <li key={row.day} className="flex items-center justify-between gap-4 px-4 py-2">
            <button
              type="button"
              className="text-left text-accent hover:underline max-md:min-h-thumb"
              onClick={() => onPick(row.day)}
            >
              {formatDay(row.day, locale)}
            </button>
            <span className="whitespace-nowrap tabular-nums">
              <Saved value={row.saved} digits={0} />
            </span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function Month({ unitId, period, day, onPick }: {
  unitId: number;
  period: string;
  day: string | null;
  onPick: (day: string) => void;
}) {
  const { t } = usePreferences();
  const query = useShadowMonth(unitId, period);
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
  const rows = query.data;
  const table = <DayTable rows={rows} onPick={onPick} />;
  const chosen = rows.find((row) => row.day === day);
  const first = mostDifferent(rows, 1)[0] ?? rows.findLast((row) => row.compared > 0);
  const shown = chosen ?? first;
  const dim = query.isPlaceholderData ? "opacity-60" : "";
  if (!first) {
    return (
      <div className={`space-y-4 ${dim}`}>
        {shown && <DayChart row={shown} />}
        <Card>
          <EmptyState
            icon={GitCompareArrows}
            title={t("shadow.none")}
            text={t("shadow.noneHint")}
          />
          {rows.length > 0 && table}
        </Card>
      </div>
    );
  }
  return (
    <div className={`space-y-4 ${dim}`}>
      <Cards rows={rows} />
      <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,5fr)_minmax(0,2fr)]">
        {shown && <DayChart row={shown} />}
        <Most rows={rows} onPick={onPick} />
      </div>
      <Card>{table}</Card>
      <p className="text-xs text-muted">{t("shadow.limits")}</p>
    </div>
  );
}

export function ShadowPage() {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const [entering, setEntering] = useState(false);
  const file = useShadowFile();
  const canEnter = useMe().data?.role !== "viewer";
  const query = useCollection("settlement-units");
  const units = query.data ?? [];
  const unit = units.find((row) => String(row.id) === params.get("unit")) ?? units[0];
  const yesterday = addDays(marketToday(), -1);
  const months = monthsBack(yesterday, 13);
  const period = months.find((month) => month === params.get("month")) ?? months[0]!;
  const day = params.get("day");
  const choose = (key: string, value: string) =>
    setParams((current) => {
      current.set(key, value);
      if (key === "month") current.delete("day");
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
  } else if (unit) {
    content = (
      <Month unitId={unit.id} period={period} day={day} onPick={(next) => choose("day", next)} />
    );
  } else if (query.data) {
    content = (
      <Card>
        <EmptyState icon={Layers} title={t("forecast.noUnit")} text={t("imbalance.noUnitHint")} />
      </Card>
    );
  }
  return (
    <Page
      title={t("nav.shadow")}
      subtitle={unit?.name}
      actions={
        <>
          {units.length > 1 && (
            <select
              aria-label={t("shadow.unit")}
              className={`${INPUT_CLASS} md:!w-auto`}
              value={unit?.id}
              onChange={(event) => choose("unit", event.target.value)}
            >
              {units.map((row) => (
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
          {unit && (
            <Button
              icon={Download}
              disabled={file.isPending}
              onClick={() =>
                file.mutate(
                  { unitId: unit.id, period },
                  { onError: (error) => toast("fail", explainError(error, t)) },
                )
              }
            >
              Excel
            </Button>
          )}
          {unit && canEnter && (
            <Button variant="primary" icon={PencilLine} onClick={() => setEntering(true)}>
              {t("shadow.enter")}
            </Button>
          )}
        </>
      }
    >
      {content}
      {entering && unit && (
        <GivenDrawer
          unitId={unit.id}
          day={day?.startsWith(period.slice(0, 7)) ? day : yesterday}
          period={period}
          onClose={() => setEntering(false)}
        />
      )}
    </Page>
  );
}
