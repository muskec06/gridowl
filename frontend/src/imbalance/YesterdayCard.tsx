// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Link } from "react-router";
import { type Participant, useImbalanceMonth, useImbalanceParticipants } from "@/api/imbalance";
import { StatCard } from "@/components/StatCard";
import { addDays, marketToday } from "@/lib/day";
import { formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { share, sumOf } from "./sums";

function Yesterday({ party, day, named }: { party: Participant; day: string; named: boolean }) {
  const { t, locale } = usePreferences();
  const query = useImbalanceMonth(party.id, day);
  const row = query.data?.find((found) => found.day === day);
  const known = row !== undefined && row.hours > 0;
  const text = known
    ? t("today.imbalanceNote", {
        mwh: formatNumber(row.shortage_mwh + row.surplus_mwh, locale, 1),
        percent: formatNumber(share(sumOf([row])), locale, 1),
      })
    : t("today.imbalanceNone");
  return (
    <StatCard
      label={named ? `${t("today.imbalance")} · ${party.name}` : t("today.imbalance")}
      loading={query.isPending}
      value={formatNumber(known ? row.cost : null, locale, 0)}
      unit={known ? "TRY" : undefined}
      note={
        query.isError ? (
          t("state.errorText")
        ) : (
          <Link
            className="text-accent hover:underline"
            to={`/imbalance?day=${day}&party=${party.id}`}
          >
            {text}
          </Link>
        )
      }
    />
  );
}

/** What yesterday's imbalance cost, one card for each participant. */
export function YesterdayCards() {
  const { t } = usePreferences();
  const day = addDays(marketToday(), -1);
  const query = useImbalanceParticipants(day);
  if (query.isError) {
    return <StatCard label={t("today.imbalance")} value="–" note={t("state.errorText")} />;
  }
  return query.data?.map((party) => (
    <Yesterday key={party.id} party={party} day={day} named={query.data.length > 1} />
  ));
}
