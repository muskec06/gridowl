// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Maximize } from "lucide-react";
import { lazy, Suspense, useRef } from "react";
import { usePreferences } from "@/preferences";
import { IconButton } from "./Button";
import { Skeleton } from "./Skeleton";

export interface Point {
  /** ISO start of the hour, day or month. */
  start: string;
  value: number | null;
  /** The value stands on something other than readings; drawn as such. */
  provisional: boolean;
  /** Said in the tooltip under the value. */
  note?: string;
  /** Drawn as a warning. */
  flagged?: boolean;
}

export interface TimeSeriesChartProps {
  /** What is drawn; also the text for screen readers. */
  label: string;
  provisionalLabel: string;
  unit: string;
  points: Point[];
  step: "hour" | "day" | "month";
  /** A second line to hold against the first; one value per point. Hours only. */
  comparison?: { label: string; values: (number | null)[] };
  /** What the values should stay under, drawn as a line; one value per point. Hours only. */
  limit?: { label: string; values: (number | null)[] };
  /** Each value holds for its whole hour, not just at its start. */
  stepped?: boolean;
  /** What a flagged point means. */
  flagLabel?: string;
  digits?: number;
  /** For a chart that accompanies another one. */
  low?: boolean;
}

const Canvas = lazy(() => import("./TimeSeriesCanvas"));

function Key({ color, dashed, children }: { color: string; dashed?: boolean; children: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        aria-hidden
        className={`w-4 border-t-2 ${dashed ? "border-dashed" : ""} ${color}`}
      />
      {children}
    </span>
  );
}

/** Energy over time: a line for hours, bars for days and months; wheel or drag to zoom. */
export function TimeSeriesChart(props: TimeSeriesChartProps) {
  const { t } = usePreferences();
  const box = useRef<HTMLElement>(null);
  const { label, provisionalLabel, unit, points, comparison, limit, flagLabel, low } = props;
  return (
    <figure ref={box} className={`flex flex-col bg-surface p-4 ${low ? "h-44" : "h-80"}`}>
      <figcaption className="flex items-center gap-4 text-xs text-muted">
        <span>{unit}</span>
        <Key color="border-accent">{label}</Key>
        {comparison && <Key color="border-ink">{comparison.label}</Key>}
        {points.some((point) => point.provisional) && (
          <Key color="border-wait" dashed>
            {provisionalLabel}
          </Key>
        )}
        {limit && (
          <Key color="border-muted" dashed>
            {limit.label}
          </Key>
        )}
        {flagLabel && points.some((point) => point.flagged) && (
          <Key color="border-fail">{flagLabel}</Key>
        )}
        <span className="flex-1" />
        <IconButton
          icon={Maximize}
          label={t("chart.fullScreen")}
          onClick={() => void box.current?.requestFullscreen()}
        />
      </figcaption>
      <div className="min-h-0 flex-1">
        <Suspense fallback={<Skeleton className="h-full w-full" />}>
          <Canvas {...props} />
        </Suspense>
      </div>
    </figure>
  );
}
