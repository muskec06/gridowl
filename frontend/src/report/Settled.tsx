// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ReactNode } from "react";
import type { MonthReport, Parts, Totals } from "@/api/report";
import { Signed } from "@/components/Signed";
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
  <td className="whitespace-nowrap px-4 py-2 text-right tabular-nums">{children}</td>
);

/** The charge for leaving the schedule, beside the invoice. */
export function DeviationLine({ charge }: { charge: NonNullable<MonthReport["deviation"]> }) {
  const { t, locale } = usePreferences();
  return (
    <div className="flex flex-wrap gap-x-8 gap-y-2 px-4 py-3 tabular-nums">
      <span>
        <span className="text-muted">{t("deviation.computed")}: </span>
        <Signed value={charge.amount} unit="TRY" />
      </span>
      <span>
        <span className="text-muted">{t("deviation.invoiced")}: </span>
        {charge.invoiced === null ? (
          t("deviation.notInvoiced")
        ) : (
          <Signed value={charge.invoiced} unit="TRY" />
        )}
      </span>
      <span className="text-muted">
        {t("deviation.monthNote", {
          count: charge.outside_hours,
          mwh: formatNumber(charge.outside_mwh, locale),
          hours: charge.hours,
          all: charge.hours_expected,
        })}
      </span>
    </div>
  );
}

/** The own calculation line by line, beside the settlement where there is one. */
export function TotalsTable({ report }: { report: MonthReport }) {
  const { t, locale } = usePreferences();
  const { totals, settled } = report;
  // withdrawn or supplied, whichever it is on the whole
  const way = (totals.metered_mwh || (settled?.totals.metered_mwh ?? 0)) < 0 ? -1 : 1;
  const metered = way < 0 ? "report.consumed" : "report.generated";
  const energy = (key: keyof Totals, of: Totals) =>
    key === "metered_mwh" ? way * of[key] : of[key];
  const cell = (key: keyof Totals, unit: string, of: Totals) =>
    unit === "TRY" ? <Signed digits={0} value={of[key]} /> : formatNumber(energy(key, of), locale);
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
              <td className="whitespace-nowrap px-4 py-2">{`${t(key === "metered_mwh" ? metered : `report.${key}`)} (${unit})`}</td>
              <Num>{cell(key, unit, totals)}</Num>
              {settled && (
                <>
                  <Num>{cell(key, unit, settled.totals)}</Num>
                  <Num>
                    {unit === "TRY" ? (
                      <Signed kind="gap" digits={0} value={settled.totals[key] - totals[key]} />
                    ) : (
                      formatNumber(energy(key, settled.totals) - energy(key, totals), locale)
                    )}
                  </Num>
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
  const { t } = usePreferences();
  return (
    <table className="w-full">
      <tbody>
        {PARTS.map((part) => (
          <tr key={part} className="border-b border-line">
            <td className="px-4 py-2">
              {t(`report.part.${part}`)}
              <div className="text-xs text-muted">{t(`report.part.${part}Hint`)}</div>
            </td>
            <Num><Signed kind="gap" value={parts[part]} /></Num>
          </tr>
        ))}
        <tr className="font-medium">
          <td className="px-4 py-2">{t("report.gap")}</td>
          <Num><Signed kind="gap" value={gap} /></Num>
        </tr>
      </tbody>
    </table>
  );
}
