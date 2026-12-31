// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ReactNode } from "react";
import { usePreferences } from "@/preferences";

export interface HeatRow {
  id: number;
  label: ReactNode;
  /** One per column: 0 to 1, or null when there is nothing to expect. */
  values: (number | null)[];
}

interface HeatStripProps {
  caption: string;
  rowHeading: string;
  columns: string[];
  rows: HeatRow[];
}

/** One hue, five steps; a full cell is quiet and strong, a gap is a hole. */
const TONES = ["bg-raised", "bg-accent/20", "bg-accent/40", "bg-accent/60", "bg-accent/80"];
const tone = (value: number) =>
  value >= 1 ? TONES[4] : value <= 0 ? TONES[0] : TONES[Math.min(3, 1 + Math.floor(value * 3))];

/** Rows × columns of shares as coloured cells; each cell says its value on hover. */
export function HeatStrip({ caption, rowHeading, columns, rows }: HeatStripProps) {
  const { t, locale } = usePreferences();
  const percent = new Intl.NumberFormat(locale, { style: "percent" });
  return (
    <div className="space-y-2 p-4">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] table-fixed border-separate border-spacing-x-px border-spacing-y-1">
          <caption className="sr-only">{caption}</caption>
          <colgroup>
            <col className="w-48 max-md:w-32" />
            {columns.map((column) => (
              <col key={column} />
            ))}
          </colgroup>
          <thead>
            <tr>
              <th scope="col" className="p-0">
                <span className="sr-only">{rowHeading}</span>
              </th>
              {columns.map((column, i) => (
                <th key={column} scope="col" className="relative h-5 p-0 text-xs font-normal text-muted">
                  <span className="sr-only">{column}</span>
                  {i % Math.ceil(columns.length / 8) === 0 && i <= columns.length - columns.length / 12 && (
                    <span aria-hidden className="absolute left-0 top-0 whitespace-nowrap">
                      {column}
                    </span>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <th scope="row" className="truncate pr-3 text-left font-normal">
                  {row.label}
                </th>
                {row.values.map((value, i) => {
                  const text = value === null ? "–" : percent.format(value);
                  return (
                    <td
                      key={columns[i]}
                      title={`${columns[i]}: ${text}`}
                      className={`h-5 rounded-[2px] p-0 hover:ring-1 hover:ring-ink ${value === null ? "" : tone(value)}`}
                    >
                      <span className="sr-only">{text}</span>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div aria-hidden className="flex items-center justify-end gap-1 text-xs text-muted">
        {t("heat.none")}
        {TONES.map((name) => (
          <span key={name} className={`h-3 w-4 rounded-[2px] ${name}`} />
        ))}
        {t("heat.all")}
      </div>
    </div>
  );
}
