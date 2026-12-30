// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Link } from "react-router";
import type { Direction, Meter } from "@/api/masterData";
import {
  energy,
  type MeterRate,
  RATE_DAYS,
  useReadingRate,
  useTotalReadings,
} from "@/api/readings";
import { ErrorState } from "@/components/ErrorState";
import { HeatStrip } from "@/components/HeatStrip";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { addDays } from "@/lib/day";
import { formatDayMonth, formatNumber } from "@/lib/format";
import { type DayRange, daysIn, stepFor } from "@/lib/range";
import { EnergyChart } from "@/meters/MeterReadings";
import { arrivedSpan, stepOf } from "@/meters/quality";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

const MAP_DAYS = 92;
const TITLE = { consumption: "portfolio.consumption", generation: "portfolio.generation" } as const;

/** Whether every reading that is due has arrived. */
function CompleteBadge({ rates }: { rates: MeterRate[] }) {
  const { t } = usePreferences();
  const open = rates
    .flatMap((rate) => rate.days)
    .reduce((hours, day) => hours + day.due - day.arrived, 0);
  return open === 0 ? (
    <StatusBadge status="ok">{t("portfolio.complete")}</StatusBadge>
  ) : (
    <StatusBadge status="wait">{t("portfolio.incomplete", { hours: open })}</StatusBadge>
  );
}

interface TotalProps {
  kind: Direction;
  range: DayRange;
  rates: MeterRate[] | undefined;
}

/** Sum of the active meters of one kind, with the badge that says how far to trust it. */
function Total({ kind, range, rates }: TotalProps) {
  const { t, locale } = usePreferences();
  const total = useTotalReadings(kind, range, stepFor(range));
  if (total.isPending) return <SkeletonRows rows={8} />;
  if (total.isError) return <ErrorState onRetry={() => void total.refetch()} />;
  const buckets = arrivedSpan(total.data);
  const sum = buckets.reduce((all, bucket) => all + (energy(bucket, kind) ?? 0), 0);
  return (
    <div className={total.isPlaceholderData ? "opacity-60" : ""}>
      <div className="flex items-center gap-3 border-b border-line px-4 py-3">
        <h2 className="text-base font-semibold">{t(TITLE[kind])}</h2>
        {rates && <CompleteBadge rates={rates} />}
        <span className="ml-auto font-semibold tabular-nums">
          {formatNumber(buckets.length ? sum : null, locale, 1)}{" "}
          <span className="font-normal text-muted">MWh</span>
        </span>
      </div>
      {buckets.length ? (
        <EnergyChart buckets={buckets} kind={kind} step={stepOf(total.data)} />
      ) : (
        <p className="p-8 text-center text-muted">{t("readings.empty")}</p>
      )}
    </div>
  );
}

function RateMap({ rates, meters }: { rates: MeterRate[]; meters: Meter[] }) {
  const { t, locale } = usePreferences();
  const columns = (rates[0]?.days ?? []).map((day) => formatDayMonth(day.day, locale));
  return (
    <Card>
      <h2 className="border-b border-line px-4 py-3 text-base font-semibold">{t("heat.title")}</h2>
      <HeatStrip
        rowHeading={t("md.meter")}
        caption={t("heat.title")}
        columns={columns.slice(-MAP_DAYS)}
        rows={rates.map(({ meter_id: id, days }) => ({
          id,
          label: (
            <Link to={`/meters/${id}`} className="text-accent hover:underline">
              {meters.find((meter) => meter.id === id)?.name}
            </Link>
          ),
          values: days.slice(-MAP_DAYS).map((day) => (day.due ? day.arrived / day.due : null)),
        }))}
      />
    </Card>
  );
}

/** Portfolio totals and the map of what has arrived, for the days of the range. */
export function Portfolio({ meters, range }: { meters: Meter[]; range: DayRange }) {
  const whole = daysIn(range) <= RATE_DAYS;
  const rateRange = whole ? range : { from: addDays(range.to, 1 - RATE_DAYS), to: range.to };
  const rate = useReadingRate(rateRange);
  const active = meters.filter((meter) => meter.active);
  const kinds = (["consumption", "generation"] as const).filter((kind) =>
    active.some((meter) => meter.kind === kind),
  );
  if (!kinds.length) return null;
  const ratesOf = (kind: Direction) =>
    rate.data?.filter((row) => active.find((meter) => meter.id === row.meter_id)?.kind === kind);
  return (
    <>
      <div className={`grid gap-4 ${kinds.length > 1 ? "xl:grid-cols-2" : ""}`}>
        {kinds.map((kind) => (
          <Card key={kind} className="min-w-0">
            <Total kind={kind} range={range} rates={whole ? ratesOf(kind) : undefined} />
          </Card>
        ))}
      </div>
      {rate.isError && (
        <Card>
          <ErrorState onRetry={() => void rate.refetch()} />
        </Card>
      )}
      {rate.data && <RateMap rates={rate.data} meters={meters} />}
    </>
  );
}
