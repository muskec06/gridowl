// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { type Preview, type UnitDayKey, usePreview, useSendOffer } from "@/api/marketOffer";
import { MWH_PER_LOT } from "@/api/offers";
import { Drawer } from "@/components/Drawer";
import { ErrorState } from "@/components/ErrorState";
import { HourGrid, SIGNED } from "@/components/HourGrid";
import { explainError } from "@/components/RecordForm";
import { Obstacles, TypeToSend } from "@/components/SendConfirm";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { formatDay, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";

const sum = (values: number[]) => values.reduce((total, value) => total + value, 0);

function Parts({ seen }: { seen: Preview }) {
  const { t, locale } = usePreferences();
  const cell = "px-4 py-2";
  const number = `${cell} text-right tabular-nums`;
  const row = (name: string, version: string, by: string, lots: number, bold = false) => (
    <tr key={name} className={`border-b border-line/60 ${bold ? "font-semibold" : ""}`}>
      <td className={cell}>{name}</td>
      <td className={cell}>{version}</td>
      <td className={cell}>{by}</td>
      <td className={number}>{formatNumber(lots, locale, 0)}</td>
      <td className={number}>{formatNumber(lots * MWH_PER_LOT, locale, 1)}</td>
    </tr>
  );
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-b border-line">
      <thead>
        <tr className="border-b border-line text-left text-xs text-muted">
          <th className={cell}>{t("md.unit")}</th>
          <th className={cell}>{t("send.version")}</th>
          <th className={cell}>{t("offer.approvedBy")}</th>
          <th className={`${cell} text-right`}>{t("offer.lots")}</th>
          <th className={`${cell} text-right`}>MWh</th>
        </tr>
      </thead>
      <tbody>
        {seen.parts.map((part) =>
          row(part.unit, String(part.version), part.approved_by ?? "–", part.lots),
        )}
        {row(t("send.total"), "", "", sum(seen.lots), true)}
      </tbody>
      </table>
    </div>
  );
}

function Confirm({ at, seen, onDone }: { at: UnitDayKey; seen: Preview; onDone: () => void }) {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const send = useSendOffer();
  const total = sum(seen.lots);
  const price = (value: number | null) => formatNumber(value, locale, 2);

  const go = () =>
    send.mutate(
      {
        ...at,
        offer_ids: seen.parts.map((part) => part.offer_id),
        market_version: seen.held?.version ?? null,
        total_lots: total,
      },
      {
        onSuccess: ({ last }) => {
          if (last) toast(last.state === "confirmed" ? "ok" : "fail", t(`send.${last.state}`));
          onDone();
        },
        onError: (error) => {
          toast("fail", explainError(error, t));
          onDone();
        },
      },
    );

  return (
    <>
      <Obstacles codes={seen.problems} />
      {seen.lacking.length > 0 && (
        <p className="flex items-start gap-2 border-b border-line p-4">
          <StatusBadge status="wait">{t("offer.warning")}</StatusBadge>
          <span>{t("send.lacking", { units: seen.lacking.join(", ") })}</span>
        </p>
      )}
      <Parts seen={seen} />
      <p className="border-b border-line px-4 py-3">
        {t("send.prices", { min: price(seen.min_price), max: price(seen.max_price) })}{" "}
        <span className="text-muted">
          {t("send.marketPrices", {
            min: price(seen.market_min_price),
            max: price(seen.market_max_price),
          })}
        </span>
      </p>
      <HourGrid
        caption={t("send.hours")}
        header={t("send.new")}
        values={seen.lots.map(String)}
        format={SIGNED}
        changed={[]}
        marked={new Map()}
        columns={[
          {
            id: "held",
            header: seen.held ? t("send.held", { version: seen.held.version }) : t("send.heldNone"),
            values: seen.held?.lots ?? seen.lots.map(() => null),
            digits: 0,
          },
          {
            id: "difference",
            header: t("offer.differenceLots"),
            values: seen.lots.map((lots, i) => lots - (seen.held?.lots[i] ?? 0)),
            digits: 0,
          },
        ]}
      />
      {seen.problems.length === 0 && (
        <TypeToSend label="send.type" total={total} pending={send.isPending} onSend={go} />
      )}
    </>
  );
}

/** What goes out, next to what the market holds; it goes only after the total was typed. */
export function SendDialog({ at, onClose }: { at: UnitDayKey; onClose: () => void }) {
  const { t, locale } = usePreferences();
  const query = usePreview(at);
  let content = <SkeletonRows rows={10} />;
  if (query.isError) {
    content = (
      <ErrorState text={explainError(query.error, t)} onRetry={() => void query.refetch()} />
    );
  } else if (query.data) {
    content = (
      <>
        <p className="border-b border-line px-4 py-3">
          <span className="font-semibold">{query.data.participant}</span>
          {` · ${formatDay(at.day, locale)}`}
          <span className="block text-muted">{t("send.binding")}</span>
        </p>
        <Confirm at={at} seen={query.data} onDone={onClose} />
      </>
    );
  }
  return (
    <Drawer title={t("send.title")} width="wide" onClose={onClose}>
      {content}
    </Drawer>
  );
}
