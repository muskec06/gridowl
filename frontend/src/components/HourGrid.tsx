// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { type ClipboardEvent, type KeyboardEvent, useRef } from "react";
import { formatNumber, formatPeriod } from "@/lib/format";
import { usePreferences } from "@/preferences";

export interface HourColumn {
  id: string;
  header: string;
  values: (number | null)[];
  digits: number;
  /** Sum under the column; left out where a sum says nothing. */
  total?: boolean;
}

interface HourGridProps {
  caption: string;
  /** What the hours hold, as typed; whole numbers unless `format` says otherwise. */
  values: string[];
  header: string;
  /** Without it the grid only shows. */
  onChange?: (values: string[]) => void;
  /** Pasted text that is not a column of whole numbers. */
  onBadPaste?: () => void;
  /** Rows whose value differs from the stored one. */
  changed: boolean[];
  /** Rows to look at, with the reason. */
  marked: Map<number, string>;
  columns: HourColumn[];
  format?: CellFormat;
}

/** What may be typed into the grid. */
export interface CellFormat {
  accept: (text: string) => boolean;
  read: (text: string) => number;
  digits: number;
}

export const isWhole = (text: string) => /^\d{1,6}$/.test(text.trim());

const WHOLE: CellFormat = { accept: isWhole, read: Number, digits: 0 };

/** Whole numbers, a sale below zero. Only for showing. */
export const SIGNED: CellFormat = {
  accept: (text) => /^-?\d+$/.test(text),
  read: Number,
  digits: 0,
};

/** Tenths, with a comma or a point. */
export const TENTHS: CellFormat = {
  accept: (text) => /^\d{1,5}([.,]\d)?$/.test(text.trim()),
  read: (text) => Number(text.trim().replace(",", ".")),
  digits: 1,
};

/** The first column of a copied spreadsheet range, or null when it is not all numbers of the format. */
export function readPaste(text: string, format = WHOLE): string[] | null {
  const cells = text
    .replace(/\r?\n$/, "")
    .split(/\r?\n/)
    .map((line) => (line.split("\t")[0] ?? "").trim());
  if (!cells.every(format.accept)) return null;
  return format === WHOLE ? cells.map((cell) => String(Number(cell))) : cells;
}

const sum = (values: (number | null)[]) => values.reduce<number>((all, v) => all + (v ?? 0), 0);

/** 24 hours with one column to fill in: arrows and Enter move, a range can be pasted. */
export function HourGrid(props: HourGridProps) {
  const { caption, values, header, onChange, onBadPaste, changed, marked, columns } = props;
  const { format = WHOLE } = props;
  const { t, locale } = usePreferences();
  const body = useRef<HTMLTableSectionElement>(null);

  const focus = (row: number) => {
    const input = body.current?.querySelectorAll("input")[row];
    input?.focus();
    input?.select();
  };
  const onKeyDown = (event: KeyboardEvent, row: number) => {
    const step = { ArrowDown: 1, Enter: event.shiftKey ? -1 : 1, ArrowUp: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    focus(row + step);
  };
  const onPaste = (event: ClipboardEvent, row: number) => {
    const text = event.clipboardData.getData("text");
    event.preventDefault();
    const cells = readPaste(text, format);
    if (!cells) {
      onBadPaste?.();
      return;
    }
    // what reaches past the last hour is a mistake in the selection, not an offer
    if (row + cells.length > values.length) {
      onBadPaste?.();
      return;
    }
    onChange?.(values.map((value, i) => cells[i - row] ?? value));
  };

  const cell = "px-3 text-right tabular-nums";
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <caption className="sr-only">{caption}</caption>
        <thead className="text-xs text-muted">
          <tr className="border-b border-line">
            <th scope="col" className="w-0">
              <span className="sr-only">{t("forecast.hour")}</span>
            </th>
            <th scope="col" className="px-3 py-2 text-right font-normal">
              {header}
            </th>
            {columns.map((column) => (
              <th key={column.id} scope="col" className="px-3 py-2 text-right font-normal">
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody ref={body}>
          {values.map((value, i) => {
            const reason = marked.get(i + 1);
            const bad = !format.accept(value);
            return (
              <tr key={i} className="h-8 border-b border-line/60 hover:bg-raised/50">
                <th
                  scope="row"
                  title={reason}
                  className={`whitespace-nowrap border-l-2 pl-3 pr-4 text-left font-normal tabular-nums ${
                    reason ? "border-l-wait text-wait" : "border-l-transparent text-muted"
                  }`}
                >
                  {formatPeriod(i + 1)}
                  {reason && <span className="sr-only">{`, ${reason}`}</span>}
                </th>
                <td className="w-24 px-1 text-right">
                  {onChange ? (
                    <input
                      aria-label={`${header} ${formatPeriod(i + 1)}`}
                      aria-invalid={bad || undefined}
                      inputMode={format.digits ? "decimal" : "numeric"}
                      value={value}
                      onChange={(event) =>
                        onChange(values.map((v, at) => (at === i ? event.target.value : v)))
                      }
                      onFocus={(event) => event.target.select()}
                      onKeyDown={(event) => onKeyDown(event, i)}
                      onPaste={(event) => onPaste(event, i)}
                      className={`h-7 w-20 max-md:h-thumb rounded border bg-transparent px-2 text-right font-medium tabular-nums ${
                        bad
                          ? "border-fail text-fail"
                          : changed[i]
                            ? "border-accent bg-accent/10"
                            : "border-line"
                      }`}
                    />
                  ) : (
                    <span className="px-2 font-medium tabular-nums">{value}</span>
                  )}
                </td>
                {columns.map((column) => (
                  <td key={column.id} className={cell}>
                    {formatNumber(column.values[i], locale, column.digits)}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
        <tfoot>
          <tr className="h-9 font-semibold">
            <th scope="row" className="pl-3 text-left">
              Σ
            </th>
            <td className="px-3 text-right tabular-nums">
              {values.every(format.accept)
                ? formatNumber(sum(values.map(format.read)), locale, format.digits)
                : "–"}
            </td>
            {columns.map((column) => (
              <td key={column.id} className={cell}>
                {column.total === false || column.values.every((v) => v === null)
                  ? ""
                  : formatNumber(sum(column.values), locale, column.digits)}
              </td>
            ))}
          </tr>
        </tfoot>
      </table>
    </div>
  );
}
