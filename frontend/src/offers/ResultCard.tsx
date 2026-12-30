// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Link } from "react-router";
import { type UnitDayKey, useMarketResult } from "@/api/marketOffer";
import { MWH_PER_LOT } from "@/api/offers";
import { ErrorState } from "@/components/ErrorState";
import { HourGrid, SIGNED } from "@/components/HourGrid";
import { StatusBadge } from "@/components/StatusBadge";
import type { MessageKey } from "@/i18n/en";
import { formatNumber } from "@/lib/format";
import { summarize } from "@/offers/result";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

const column = (id: string, header: string, values: (number | null)[], digits: number) => ({
  id,
  header,
  values,
  digits,
});

/** What the market matched for the participant, hour by hour. */
export function ResultCard({ at }: { at: UnitDayKey }) {
  const { t, locale } = usePreferences();
  const query = useMarketResult(at);
  if (query.isPending || (query.data && !query.data.connected)) return null;
  const title = (note?: string) => (
    <div className="flex flex-wrap items-baseline gap-x-3 border-b border-line px-4 py-3">
      <h2 className="text-base font-semibold">{t("result.title")}</h2>
      {note && <span className="text-muted">{note}</span>}
    </div>
  );
  if (query.isError) {
    return (
      <Card>
        {title()}
        <ErrorState onRetry={() => void query.refetch()} />
      </Card>
    );
  }
  const { participant, hours } = query.data;
  if (!hours.length) {
    return (
      <Card>
        {title(participant)}
        <p className="p-4 text-muted">
          {t("result.none")}{" "}
          <Link to="/jobs" className="text-accent hover:underline">
            {t("nav.jobs")}
          </Link>
        </p>
      </Card>
    );
  }

  const { lots, amount, ...look } = summarize(hours);
  const marked = new Map([
    ...look.prices.map((period) => [period, t("result.prices")] as const),
    ...look.apart.map((period) => [period, t("result.apart")] as const),
  ]);
  const figures = [
    [t("result.matched"), `${formatNumber(lots === null ? null : lots * MWH_PER_LOT, locale, 1)} MWh`],
    [
      t(amount !== null && amount < 0 ? "result.receive" : "result.pay"),
      `${formatNumber(amount === null ? null : Math.abs(amount), locale, 2)} TL`,
    ],
  ];
  return (
    <Card>
      {title(participant)}
      <dl className="flex flex-wrap gap-x-10 gap-y-2 px-4 py-3">
        {figures.map(([label, value]) => (
          <div key={label}>
            <dt className="text-xs text-muted">{label}</dt>
            <dd className="text-lg font-semibold tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      <ul className="space-y-2 border-b border-line px-4 pb-3">
        {(["apart", "prices", "missing"] as const)
          .filter((name) => look[name].length > 0)
          .map((name) => (
            <li key={name} className="flex items-start gap-2">
              <StatusBadge status="wait">{t("offer.warning")}</StatusBadge>
              <span>
                {t(`result.${name}` as MessageKey)}{" "}
                <span className="text-muted">
                  {t("offer.hours", {
                    hours: look[name].map((n) => String(n - 1).padStart(2, "0")).join(", "),
                  })}
                </span>
              </span>
            </li>
          ))}
        {!look.apart.length && !look.prices.length && !look.missing.length && (
          <li>
            <StatusBadge status="ok">{t("result.fine")}</StatusBadge>
          </li>
        )}
      </ul>
      <HourGrid
        caption={t("result.title")}
        header={t("result.matchedLots")}
        values={hours.map((hour) => (hour.lots === null ? "" : String(hour.lots)))}
        format={SIGNED}
        changed={[]}
        marked={marked}
        columns={[
          column("offered", t("result.offered"), hours.map((h) => h.offered_lots), 0),
          column(
            "difference",
            t("offer.differenceLots"),
            hours.map((h) =>
              h.lots === null || h.offered_lots === null ? null : h.lots - h.offered_lots,
            ),
            0,
          ),
          column("forecast", `${t("nav.forecast")} (MWh)`, hours.map((h) => h.forecast_mwh), 2),
          { ...column("price", t("result.price"), hours.map((h) => h.price), 2), total: false },
          {
            ...column("published", t("result.published"), hours.map((h) => h.published_price), 2),
            total: false,
          },
          column("amount", t("result.amount"), hours.map((h) => h.amount), 2),
        ]}
      />
    </Card>
  );
}
