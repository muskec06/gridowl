// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Layers, Scale } from "lucide-react";
import { useSearchParams } from "react-router";
import {
  type ImbalanceDay,
  useImbalanceMonth,
  useImbalanceParticipants,
} from "@/api/imbalance";
import { BarStrip } from "@/components/BarStrip";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { INPUT_CLASS } from "@/components/Field";
import { Signed } from "@/components/Signed";
import { SkeletonRows } from "@/components/Skeleton";
import { StatCard } from "@/components/StatCard";
import { DayHours } from "@/imbalance/DayHours";
import { Deviation } from "@/imbalance/Deviation";
import { DayTable } from "@/imbalance/DayTable";
import { settledDay, share, sumOf } from "@/imbalance/sums";
import { addDays, marketToday, useDeliveryDay } from "@/lib/day";
import { formatDay, formatMonth, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card, Page } from "@/shell/Page";

function Cards({ days }: { days: ImbalanceDay[] }) {
  const { t, locale } = usePreferences();
  const sum = sumOf(days);
  const known = sum.hours > 0;
  const card = (label: string, value: number, unit: string, note: string) => (
    <StatCard
      label={label}
      value={formatNumber(known ? value : null, locale, unit === "TRY" ? 0 : 2)}
      unit={known ? unit : undefined}
      note={note}
    />
  );
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      {card(
        t("imbalance.cost"),
        sum.cost,
        "TRY",
        t("imbalance.costNote", {
          value: formatNumber(sum.metered > 0 ? sum.cost / sum.metered : null, locale),
        }),
      )}
      <StatCard
        label={`${t("imbalance.amount")} (TRY)`}
        value={known ? <Signed value={sum.amount} digits={0} /> : "–"}
        note={t("imbalance.amountNote")}
      />
      {card(
        t("imbalance.shortage"),
        sum.shortage,
        "MWh",
        t("imbalance.share", { percent: formatNumber(share(sum), locale, 1) }),
      )}
      {card(t("imbalance.surplus"), sum.surplus, "MWh", t("imbalance.over", { hours: sum.hours }))}
    </div>
  );
}

function Month({ partyId, day }: { partyId: number; day: string }) {
  const { t, locale } = usePreferences();
  const [, setDay] = useDeliveryDay();
  const query = useImbalanceMonth(partyId, day);
  if (query.isPending) {
    return (
      <Card>
        <SkeletonRows rows={8} />
      </Card>
    );
  }
  if (query.isError) {
    return (
      <Card>
        <ErrorState onRetry={() => void query.refetch()} />
      </Card>
    );
  }
  const days = query.data;
  if (days.every((row) => row.hours === 0)) {
    return (
      <div className="space-y-4">
        <Card>
          <EmptyState icon={Scale} title={t("imbalance.none")} text={t("imbalance.noneHint")} />
          <DayTable rows={days} onPick={setDay} />
        </Card>
        <Deviation partyId={partyId} day={day} />
      </div>
    );
  }
  return (
    <div className={`space-y-4 ${query.isPlaceholderData ? "opacity-60" : ""}`}>
      <Cards days={days} />
      <DayHours partyId={partyId} day={day} />
      <Deviation partyId={partyId} day={day} />
      <Card>
        <BarStrip
          caption={`${t("imbalance.cost")} (TRY)`}
          bars={days.map((row) => ({
            name: formatDay(row.day, locale),
            short: String(Number(row.day.slice(8))),
            value: row.hours > 0 ? row.cost : null,
            text: formatNumber(row.hours > 0 ? row.cost : null, locale, 0),
          }))}
        />
        <div className="border-t border-line">
          <DayTable rows={days} onPick={setDay} />
        </div>
      </Card>
      <p className="text-xs text-muted">{t("imbalance.limits")}</p>
    </div>
  );
}

export function ImbalancePage() {
  const { t, locale } = usePreferences();
  const [delivery] = useDeliveryDay();
  const [params, setParams] = useSearchParams();
  const today = marketToday();
  const day = settledDay(delivery, today, addDays(today, -1));
  const query = useImbalanceParticipants(day);
  const parties = query.data ?? [];
  const party = parties.find((row) => String(row.id) === params.get("party")) ?? parties[0];
  const [year, month] = day.split("-").map(Number) as [number, number];
  let content = (
    <Card>
      <SkeletonRows rows={8} />
    </Card>
  );
  if (query.isError) {
    content = (
      <Card>
        <ErrorState onRetry={() => void query.refetch()} />
      </Card>
    );
  } else if (party) content = <Month partyId={party.id} day={day} />;
  else if (query.data) {
    content = (
      <Card>
        <EmptyState icon={Layers} title={t("forecast.noUnit")} text={t("imbalance.noUnitHint")} />
      </Card>
    );
  }
  return (
    <Page
      title={t("nav.imbalance")}
      subtitle={t("imbalance.subtitle", {
        month: formatMonth(year, month, locale),
        day: formatDay(day, locale),
      })}
      actions={
        parties.length > 1 && (
          <select
            aria-label={t("imbalance.participant")}
            className={INPUT_CLASS}
            value={party?.id}
            onChange={(event) =>
              setParams((current) => {
                current.set("party", event.target.value);
                return current;
              })
            }
          >
            {parties.map((row) => (
              <option key={row.id} value={row.id}>
                {row.name}
              </option>
            ))}
          </select>
        )
      }
    >
      {content}
    </Page>
  );
}
