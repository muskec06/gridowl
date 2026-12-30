// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ReactNode } from "react";
import type { MonthReport, Parts, Totals } from "@/api/report";
import { formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";

const LINES: { key: keyof Totals; unit: "MWh" | "TRY" }[] = [
  { key: "bought_mwh", unit: "MWh" },
  { key: "sold_mwh", unit: "MWh" },
  { key: "metered_mwh", unit: "MWh" },
  { key: "shortage_mwh", unit: "MWh" },
  { key: "surplus_mwh", unit: "MWh" },
  { key: "trade_amount", unit: "TRY" },
  { key: "imbalance_amount", unit: "TRY" },
  { key: "result", unit: "TRY" },
];
const PARTS: (keyof Parts)[] = ["trade", "metered", "other", "price", "hours"];

const Num = ({ children }: { children: ReactNode }) => (
  <td className="px-4 py-2 text-right tabular-nums">{children}</td>
);

/** The own calculation line by line, beside the settlement where there is one. */
export function TotalsTable({ report }: { report: MonthReport }) {
  const { t, locale } = usePreferences();
  const { totals, settled } = report;
  const lines = LINES.filter(({ key }) => totals[key] !== 0 || (settled?.totals[key] ?? 0) !== 0);
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead className="text-xs text-muted">
          <tr className="border-b border-line">
            <th className="px-4 py-2 text-left font-medium">{t("report.item")}</th>
            <th className="px-4 py-2 text-right font-medium">{t("report.computed")}</th>
            {settled && (
              <>
                <th className="px-4 py-2 text-right font-medium">{t("report.settled")}</th>
                <th className="px-4 py-2 text-right font-medium">{t("report.difference")}</th>
              </>
            )}
          </tr>
        </thead>
        <tbody>
          {lines.map(({ key, unit }) => (
            <tr
              key={key}
              className={`border-b border-line last:border-0 ${key === "result" ? "font-medium" : ""}`}
            >
              <td className="px-4 py-2">{`${t(`report.${key}`)} (${unit})`}</td>
              <Num>{formatNumber(totals[key], locale)}</Num>
              {settled && (
                <>
                  <Num>{formatNumber(settled.totals[key], locale)}</Num>
                  <Num>{formatNumber(settled.totals[key] - totals[key], locale)}</Num>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** What the difference of the imbalance amount is made of. */
export function PartsTable({ parts, gap }: { parts: Parts; gap: number }) {
  const { t, locale } = usePreferences();
  return (
    <table className="w-full">
      <tbody>
        {PARTS.map((part) => (
          <tr key={part} className="border-b border-line">
            <td className="px-4 py-2">
              {t(`report.part.${part}`)}
              <div className="text-xs text-muted">{t(`report.part.${part}Hint`)}</div>
            </td>
            <Num>{formatNumber(parts[part], locale)}</Num>
          </tr>
        ))}
        <tr className="font-medium">
          <td className="px-4 py-2">{t("report.gap")}</td>
          <Num>{formatNumber(gap, locale)}</Num>
        </tr>
      </tbody>
    </table>
  );
}
