// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { BarChart, LineChart } from "echarts/charts";
import { DataZoomComponent, GridComponent, TooltipComponent } from "echarts/components";
import { type EChartsType, init, use as register } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import { formatDateTime, formatNumber, MARKET_TZ } from "@/lib/format";
import { type Locale, usePreferences } from "@/preferences";
import type { Point, TimeSeriesChartProps } from "./TimeSeriesChart";

register([BarChart, LineChart, GridComponent, TooltipComponent, DataZoomComponent, CanvasRenderer]);

const wallClock = new Intl.DateTimeFormat("sv-SE", {
  timeZone: MARKET_TZ,
  dateStyle: "short",
  timeStyle: "medium",
});
/** The axis runs in UTC; feeding it Türkiye's clock time makes it show Türkiye's days. */
const axisTime = (iso: string) => Date.parse(`${wallClock.format(new Date(iso)).replace(" ", "T")}Z`);

const token = (name: string, alpha = 1) =>
  `rgba(${getComputedStyle(document.documentElement).getPropertyValue(`--${name}`).trim().split(" ").join(",")},${alpha})`;

function tooltip(props: TimeSeriesChartProps, index: number, locale: Locale): HTMLElement {
  const { label, unit, step, comparison, digits = 3 } = props;
  const point = props.points[index]!;
  const box = document.createElement("div");
  const line = (text: string, color: string, weight = "400") => {
    const row = document.createElement("div");
    row.textContent = text;
    row.style.color = color;
    row.style.fontWeight = weight;
    box.append(row);
  };
  const time = formatDateTime(point.start, locale);
  const name = (text: string) => (comparison ? `${text}: ` : "");
  const amount = (value: number | null) => `${formatNumber(value, locale, digits)} ${unit}`;
  line(name(label) + amount(point.value), token(comparison ? "accent" : "ink"), "600");
  if (comparison) {
    line(name(comparison.label) + amount(comparison.values[index] ?? null), token("ink"), "600");
  }
  line(step === "hour" ? time : time.slice(0, 10), token("muted"));
  if (point.note) line(point.note, token(point.flagged ? "fail" : point.provisional ? "wait" : "muted"));
  return box;
}

/** Readings and stand-ins as two series; the stand-ins reach to the readings next to them. */
function split(points: Point[]) {
  const time = points.map((point) => axisTime(point.start));
  const firm = points.map((p, i) => [time[i], p.provisional ? null : p.value]);
  const provisional = points.map((p, i) => {
    const near = p.provisional || points[i - 1]?.provisional || points[i + 1]?.provisional;
    return [time[i], near ? p.value : null];
  });
  return { firm, provisional };
}

const HOUR = 3_600_000;
type Datum = (number | null | undefined)[];
/** A stepped line also covers the last hour, which ends where no further point begins. */
const hold = (data: Datum[]): Datum[] => {
  const last = data.at(-1);
  return last ? [...data, [last[0]! + HOUR, last[1]]] : data;
};

const line = (type: string) => (type === "dashed" || type === "limit" ? "dashed" : "solid");

export default function TimeSeriesCanvas(props: TimeSeriesChartProps) {
  const { label, unit, points, step } = props;
  const { locale, theme } = usePreferences();
  const element = useRef<HTMLDivElement>(null);
  const chart = useRef<EChartsType | null>(null);

  useEffect(() => {
    if (!element.current) return;
    const created = init(element.current, null, { locale: "EN" });
    chart.current = created;
    const observer = new ResizeObserver(() => created.resize());
    observer.observe(element.current);
    return () => {
      observer.disconnect();
      created.dispose();
    };
  }, []);

  useEffect(() => {
    const { firm, provisional } = split(points);
    const fontFamily = getComputedStyle(document.body).fontFamily;
    const axis = { color: token("muted"), fontSize: 12, fontFamily };
    const date = (value: number, options: Intl.DateTimeFormatOptions) =>
      new Intl.DateTimeFormat(locale, { timeZone: "UTC", ...options }).format(value);
    const lines = step === "hour";
    const series = lines
      ? [
          { data: firm, color: token("accent"), type: "solid" },
          { data: provisional, color: token("wait"), type: "dashed" },
          ...(props.comparison
            ? [
                {
                  data: props.comparison.values.map((v, i) => [axisTime(points[i]!.start), v]),
                  color: token("ink"),
                  type: "solid",
                },
              ]
            : []),
          ...(props.limit
            ? [
                {
                  data: points.map((p, i) => [axisTime(p.start), props.limit!.values[i]]),
                  color: token("muted"),
                  type: "limit",
                },
              ]
            : []),
          {
            data: points.map((p) => [axisTime(p.start), p.flagged ? p.value : null]),
            color: token("fail"),
            type: "dots",
          },
        ].map(({ data, color, type }) => ({
          type: "line" as const,
          data: props.stepped && type !== "dots" ? hold(data) : data,
          step: props.stepped || type === "limit" ? ("end" as const) : undefined,
          showSymbol: type === "dots",
          showAllSymbol: true,
          symbol: "circle",
          symbolSize: 8,
          color,
          lineStyle: { width: type === "dots" ? 0 : 2, type: line(type) },
        }))
      : [
          {
            type: "bar" as const,
            barMaxWidth: 24,
            data: points.map((point) => ({
              value: [axisTime(point.start), point.value],
              itemStyle: {
                borderRadius: [4, 4, 0, 0],
                color: token(point.flagged ? "fail" : point.provisional ? "wait" : "accent"),
              },
            })),
          },
        ];
    chart.current?.setOption(
      {
        useUTC: true,
        darkMode: theme === "dark", // the tokens below change with it
        animation: false,
        grid: { left: 8, right: 8, top: 16, bottom: 4, containLabel: true },
        xAxis: {
          type: "time",
          axisLabel: {
            ...axis,
            hideOverlap: true,
            formatter: (value: number) => {
              if (step === "month") return date(value, { month: "short", year: "2-digit" });
              if (value % 86_400_000 === 0) return date(value, { day: "numeric", month: "short" });
              return date(value, { hour: "2-digit", minute: "2-digit" });
            },
          },
          axisLine: { lineStyle: { color: token("line") } },
          axisTick: { show: false },
          minInterval: step === "hour" ? 3_600_000 : 86_400_000,
        },
        yAxis: {
          type: "value",
          splitNumber: props.low ? 2 : 5,
          axisLabel: {
            ...axis,
            formatter: (value: number) => new Intl.NumberFormat(locale).format(value),
          },
          splitLine: { lineStyle: { color: token("line", 0.6) } },
        },
        dataZoom: [{ type: "inside", minValueSpan: step === "hour" ? 6 * 3_600_000 : undefined }],
        tooltip: {
          trigger: "axis",
          axisPointer: { type: lines ? "line" : "shadow", lineStyle: { color: token("muted") } },
          backgroundColor: token("raised"),
          borderColor: token("line"),
          textStyle: { fontSize: 12, fontFamily },
          formatter: (hovered: unknown) => {
            const first = (hovered as { dataIndex: number }[])[0];
            if (!first || !points.length) return "";
            return tooltip(props, Math.min(first.dataIndex, points.length - 1), locale);
          },
        },
        series,
      },
      { replaceMerge: ["series"] },
    );
  }, [props, points, step, locale, theme]);

  return <div ref={element} role="img" aria-label={`${label}, ${unit}`} className="h-full w-full" />;
}
