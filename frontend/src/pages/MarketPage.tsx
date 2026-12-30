// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { CalendarCheck, ChartCandlestick } from "lucide-react";
import { type MarketDay, type MarketHour, type Mean, useMarketDay } from "@/api/market";
import { Button } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { StatCard } from "@/components/StatCard";
import { StatusBadge } from "@/components/StatusBadge";
import { TimeSeriesChart } from "@/components/TimeSeriesChart";
import { marketToday, useDeliveryDay } from "@/lib/day";
import { formatDay, formatMonth, formatNumber, formatPeriod } from "@/lib/format";
import { DIRECTION, DirectionStrip } from "@/market/DirectionStrip";
import { mean } from "@/market/means";
import { hoursOf } from "@/notices/numbers";
import { usePreferences } from "@/preferences";
import { Card, Page } from "@/shell/Page";

const UNIT = "TRY/MWh";

function Cards({ market, day }: { market: MarketDay; day: string }) {
  const { t, locale } = usePreferences();
  const [year, month] = day.split("-").map(Number) as [number, number];
  const monthName = formatMonth(year, month, locale);
  const { hours } = market;
  const card = (label: string, { value, hours: count }: Mean, note?: string) => (
    <StatCard
      label={label}
      value={formatNumber(value, locale)}
      unit={value === null ? undefined : UNIT}
      note={note ?? t("market.meanOf", { hours: count })}
    />
  );
  const provisional = hours.some((hour) => hour.ptf !== null && !hour.ptf_final);
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      {card(
        t("market.dayMean", { name: "PTF" }),
        mean(hours.map((hour) => hour.ptf)),
        provisional ? t("market.provisionalNote") : undefined,
      )}
      {card(t("market.dayMean", { name: "SMF" }), mean(hours.map((hour) => hour.smf)))}
      {card(`PTF, ${monthName}`, market.ptf_month)}
      {card(`SMF, ${monthName}`, market.smf_month)}
    </div>
  );
}

interface Row extends MarketHour {
  period: number;
  difference: number | null;
}

function HourTable({ hours }: { hours: MarketHour[] }) {
  const { t, locale } = usePreferences();
  const rows: Row[] = hours.map((hour, i) => ({
    ...hour,
    period: i + 1,
    difference: hour.ptf === null || hour.smf === null ? null : hour.smf - hour.ptf,
  }));
  const price = (id: "ptf" | "smf" | "difference", header: string): ColumnDef<Row, unknown> => ({
    id,
    header: `${header} (${UNIT})`,
    meta: { numeric: true },
    accessorFn: (row) => row[id],
    cell: ({ getValue }) => formatNumber(getValue() as number | null, locale),
  });
  const columns: ColumnDef<Row, unknown>[] = [
    { id: "hour", header: t("forecast.hour"), accessorFn: (row) => formatPeriod(row.period) },
    {
      ...price("ptf", "PTF"),
      cell: ({ row: { original: row } }) => (
        <span className={row.ptf !== null && !row.ptf_final ? "text-wait" : ""}>
          {formatNumber(row.ptf, locale)}
          {row.ptf !== null && !row.ptf_final && ` (${t("market.provisional")})`}
        </span>
      ),
    },
    price("smf", "SMF"),
    price("difference", t("market.difference")),
    {
      id: "direction",
      header: t("market.direction"),
      accessorFn: (row) => (row.direction ? t(`market.${row.direction}`) : "–"),
      cell: ({ row: { original: row }, getValue }) => {
        if (!row.direction) return "–";
        const { icon: Icon, ink } = DIRECTION[row.direction];
        return (
          <span className="inline-flex items-center gap-1.5">
            <Icon size={14} aria-hidden className={ink} />
            {getValue() as string}
          </span>
        );
      },
    },
  ];
  return (
    <DataTable name="market" rows={rows} columns={columns} rowId={(row) => row.hour} empty={null} />
  );
}

/** TPYS and the Transparency platform should say the same. */
function OperatorDiffers({ hours }: { hours: MarketHour[] }) {
  const { t, locale } = usePreferences();
  const other = hours.flatMap((hour, i) => (hour.operator_differs ? [i + 1] : []));
  if (other.length === 0) return null;
  const first = hours[other[0]! - 1]!;
  return (
    <p className="flex flex-wrap items-start gap-2 border-t border-line px-4 py-3">
      <StatusBadge status="wait">{t("offer.warning")}</StatusBadge>
      <span>{t("market.operatorDiffers", { hours: hoursOf(other) })}</span>
      <span className="text-muted">
        {t("market.operatorFirst", {
          hour: formatPeriod(other[0]!),
          price: formatNumber(first.operator_smf, locale),
        })}
      </span>
    </p>
  );
}

function Nothing({ day, onDay }: { day: string; onDay: (day: string) => void }) {
  const { t } = usePreferences();
  const today = marketToday();
  return (
    <Card>
      <EmptyState
        icon={ChartCandlestick}
        title={t("page.market.empty")}
        text={t(day > today ? "market.emptyAhead" : "market.emptyPast")}
      />
      {day !== today && (
        <div className="flex justify-center pb-8">
          <Button icon={CalendarCheck} onClick={() => onDay(today)}>
            {t("market.showToday")}
          </Button>
        </div>
      )}
    </Card>
  );
}

export function MarketPage() {
  const { t, locale } = usePreferences();
  const [day, setDay] = useDeliveryDay();
  const query = useMarketDay(day);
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
  } else if (query.data?.hours.every((hour) => hour.ptf === null && hour.smf === null)) {
    content = <Nothing day={day} onDay={setDay} />;
  } else if (query.data) {
    const { hours } = query.data;
    content = (
      <div className={`flex flex-col gap-4 ${query.isPlaceholderData ? "opacity-60" : ""}`}>
        <Cards market={query.data} day={day} />
        <Card>
          <TimeSeriesChart
            label="PTF"
            provisionalLabel={t("market.provisionalPtf")}
            unit={UNIT}
            step="hour"
            digits={2}
            stepped
            points={hours.map((hour) => ({
              start: hour.hour,
              value: hour.ptf,
              provisional: hour.ptf !== null && !hour.ptf_final,
              note: hour.ptf !== null && !hour.ptf_final ? t("market.provisional") : undefined,
            }))}
            comparison={
              hours.some((hour) => hour.smf !== null)
                ? { label: "SMF", values: hours.map((hour) => hour.smf) }
                : undefined
            }
          />
          <DirectionStrip hours={hours} />
          <OperatorDiffers hours={hours} />
          <div className="border-t border-line">
            <HourTable hours={hours} />
          </div>
        </Card>
      </div>
    );
  }
  return (
    <Page title={t("nav.market")} subtitle={formatDay(day, locale)}>
      {content}
    </Page>
  );
}
