// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { Gauge } from "lucide-react";
import type { UseQueryResult } from "@tanstack/react-query";
import type { Direction, Meter } from "@/api/masterData";
import { type Bucket, energy, type Step, useMeterReadings } from "@/api/readings";
import { DataTable } from "@/components/DataTable";
import { DateRangePicker } from "@/components/DateRangePicker";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { TimeSeriesChart } from "@/components/TimeSeriesChart";
import { formatDateTime, formatNumber } from "@/lib/format";
import { type DayRange, stepFor, useDayRange } from "@/lib/range";
import { arrivedSpan, isProvisional, QUALITY, qualityOf, stepOf } from "@/meters/quality";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

/** A plant's buckets also count the hours above its installed power. */
type Reading = Bucket & { above?: number };

const LABEL = { consumption: "md.consumption", generation: "md.generation" } as const;

function useBucketTime(step: Step) {
  const { locale } = usePreferences();
  return (bucket: Bucket) => {
    const text = formatDateTime(bucket.start, locale);
    return step === "hour" ? text : text.slice(0, 10);
  };
}

/** Chart of buckets; hours that stand on fills are drawn dashed in the waiting colour. */
export function EnergyChart(props: {
  buckets: Reading[];
  kind: Direction;
  step: Step;
  /** What the plant can give in an hour, by its start. Hours only. */
  limit?: Map<string, number>;
}) {
  const { buckets, kind, step, limit } = props;
  const { t } = usePreferences();
  return (
    <TimeSeriesChart
      label={t(LABEL[kind])}
      provisionalLabel={t("quality.provisional")}
      unit="MWh"
      step={step}
      limit={
        limit && step === "hour"
          ? {
              label: t("outage.availablePower"),
              values: buckets.map((bucket) => limit.get(bucket.start) ?? null),
            }
          : undefined
      }
      flagLabel={t("plant.above")}
      points={buckets.map((bucket) => {
        const quality = qualityOf(bucket);
        return {
          start: bucket.start,
          value: energy(bucket, kind),
          provisional: isProvisional(quality),
          flagged: !!bucket.above,
          note: bucket.above ? t("plant.above") : t(QUALITY[quality].label),
        };
      })}
    />
  );
}

function ReadingTable({ buckets, kind, step }: { buckets: Reading[]; kind: Direction; step: Step }) {
  const { t, locale } = usePreferences();
  const time = useBucketTime(step);
  const value = (of: Direction): ColumnDef<Reading, unknown> => ({
    id: of,
    header: `${t(LABEL[of])} (MWh)`,
    meta: { numeric: true, hidden: of !== kind },
    accessorFn: (bucket) => energy(bucket, of),
    cell: ({ getValue }) => formatNumber(getValue() as number | null, locale, 3),
  });
  const columns: ColumnDef<Reading, unknown>[] = [
    {
      id: "start",
      header: t("readings.start"),
      accessorFn: time,
      sortingFn: (a, b) => a.original.start.localeCompare(b.original.start),
    },
    value("consumption"),
    value("generation"),
    {
      id: "quality",
      header: t("readings.quality"),
      accessorFn: (bucket) => t(QUALITY[qualityOf(bucket)].label),
      cell: ({ row, getValue }) => (
        <StatusBadge status={QUALITY[qualityOf(row.original)].status}>
          {String(getValue())}
        </StatusBadge>
      ),
    },
    ...(buckets.some((bucket) => bucket.above)
      ? [
          {
            id: "above",
            header: t("plant.aboveHours"),
            meta: { numeric: true },
            accessorFn: (bucket: Reading) => bucket.above,
          },
        ]
      : []),
  ];
  return (
    <DataTable
      name="readings"
      rows={buckets}
      columns={columns}
      rowId={(bucket) => bucket.start}
      empty={null}
    />
  );
}

interface ReadingsProps {
  kind: Direction;
  range: DayRange;
  onRange: (range: DayRange) => void;
  readings: UseQueryResult<Reading[]>;
  limit?: Map<string, number>;
}

/** Range, chart and table of whatever was asked for the range. */
export function Readings({ kind, range, onRange, readings, limit }: ReadingsProps) {
  const { t } = usePreferences();
  let content = <SkeletonRows rows={8} />;
  if (readings.isError) content = <ErrorState onRetry={() => void readings.refetch()} />;
  else if (readings.data) {
    // hours to come and hours before the first reading are not rows
    const buckets = arrivedSpan(readings.data);
    // the data shown may still be that of the former range
    const shownStep = stepOf(readings.data);
    content = buckets.length ? (
      <div className={readings.isPlaceholderData ? "opacity-60" : ""}>
        <EnergyChart buckets={buckets} kind={kind} step={shownStep} limit={limit} />
        <div className="border-t border-line">
          <ReadingTable buckets={buckets} kind={kind} step={shownStep} />
        </div>
      </div>
    ) : (
      <EmptyState icon={Gauge} title={t("readings.empty")} text={t("readings.emptyHint")} />
    );
  }
  return (
    <>
      <DateRangePicker range={range} onChange={onRange} />
      <Card>{content}</Card>
    </>
  );
}

/** A meter's readings over the range in the address, as chart and table. */
export function MeterReadings({ meter }: { meter: Meter }) {
  const [range, setRange] = useDayRange();
  const readings = useMeterReadings(meter.id, range, stepFor(range));
  return <Readings kind={meter.kind} range={range} onRange={setRange} readings={readings} />;
}
