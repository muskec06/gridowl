// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { Gauge } from "lucide-react";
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
import { stepFor, useDayRange } from "@/lib/range";
import { isProvisional, QUALITY, qualityOf } from "@/meters/quality";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

const LABEL = { consumption: "md.consumption", generation: "md.generation" } as const;

function useBucketTime(step: Step) {
  const { locale } = usePreferences();
  return (bucket: Bucket) => {
    const text = formatDateTime(bucket.start, locale);
    return step === "hour" ? text : text.slice(0, 10);
  };
}

/** Chart of buckets; hours that stand on fills are drawn dashed in the waiting colour. */
export function EnergyChart(props: { buckets: Bucket[]; kind: Direction; step: Step }) {
  const { buckets, kind, step } = props;
  const { t } = usePreferences();
  return (
    <TimeSeriesChart
      label={t(LABEL[kind])}
      provisionalLabel={t("quality.provisional")}
      unit="MWh"
      step={step}
      points={buckets.map((bucket) => {
        const quality = qualityOf(bucket);
        return {
          start: bucket.start,
          value: energy(bucket, kind),
          provisional: isProvisional(quality),
          note: t(QUALITY[quality].label),
        };
      })}
    />
  );
}

function ReadingTable({ buckets, meter, step }: { buckets: Bucket[]; meter: Meter; step: Step }) {
  const { t, locale } = usePreferences();
  const time = useBucketTime(step);
  const value = (kind: Direction): ColumnDef<Bucket, unknown> => ({
    id: kind,
    header: `${t(LABEL[kind])} (MWh)`,
    meta: { numeric: true, hidden: kind !== meter.kind },
    accessorFn: (bucket) => energy(bucket, kind),
    cell: ({ getValue }) => formatNumber(getValue() as number | null, locale, 3),
  });
  const columns: ColumnDef<Bucket, unknown>[] = [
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

/** A meter's readings over the range in the address, as chart and table. */
export function MeterReadings({ meter }: { meter: Meter }) {
  const { t } = usePreferences();
  const [range, setRange] = useDayRange();
  const step = stepFor(range);
  const readings = useMeterReadings(meter.id, range, step);

  let content = <SkeletonRows rows={8} />;
  if (readings.isError) content = <ErrorState onRetry={() => void readings.refetch()} />;
  else if (readings.data) {
    // hours to come and hours before the first reading are not rows
    const arrived = readings.data.filter((bucket) => bucket.present > 0);
    const first = readings.data.indexOf(arrived[0] as Bucket);
    const last = readings.data.indexOf(arrived.at(-1) as Bucket);
    const buckets = readings.data.slice(first, last + 1);
    // the step belongs to the data shown, which may still be that of the former range
    const shownStep = readings.isPlaceholderData ? stepOf(readings.data) : step;
    content = arrived.length ? (
      <div className={readings.isPlaceholderData ? "opacity-60" : ""}>
        <EnergyChart buckets={buckets} kind={meter.kind} step={shownStep} />
        <div className="border-t border-line">
          <ReadingTable buckets={buckets} meter={meter} step={shownStep} />
        </div>
      </div>
    ) : (
      <EmptyState icon={Gauge} title={t("readings.empty")} text={t("readings.emptyHint")} />
    );
  }
  return (
    <>
      <DateRangePicker range={range} onChange={setRange} />
      <Card>{content}</Card>
    </>
  );
}

function stepOf(buckets: Bucket[]): Step {
  const expected = buckets[0]?.expected ?? 1;
  if (expected === 1) return "hour";
  return expected === 24 ? "day" : "month";
}
