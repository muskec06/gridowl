// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Check, Save } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import { MWH_PER_LOT, type Offer, useApproveOffer, useChangeOffer } from "@/api/offers";
import { Button } from "@/components/Button";
import { INPUT_CLASS } from "@/components/Field";
import { HourGrid, isWhole } from "@/components/HourGrid";
import { explainError } from "@/components/RecordForm";
import { StatusBadge } from "@/components/StatusBadge";
import { TimeSeriesChart } from "@/components/TimeSeriesChart";
import { useToast } from "@/components/Toast";
import type { MessageKey } from "@/i18n/en";
import { formatNumber } from "@/lib/format";
import { unsavedOf, useKeepUnsaved } from "@/lib/unsaved";
import { Files } from "@/offers/Files";
import { MarketOffer } from "@/offers/MarketOffer";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

export const STATE = {
  draft: "wait",
  approved: "ok",
  cancelled: "info",
} as const;

function Issues({ offer }: { offer: Offer }) {
  const { t } = usePreferences();
  if (!offer.issues.length) {
    return (
      <p className="p-4">
        <StatusBadge status="ok">{t("offer.noIssues")}</StatusBadge>
      </p>
    );
  }
  return (
    <ul className="space-y-2 p-4">
      {offer.issues.map(({ code, level, periods }) => (
        <li key={code} className="flex items-start gap-2">
          <StatusBadge status={level === "error" ? "fail" : "wait"}>
            {t(`offer.${level}`)}
          </StatusBadge>
          <span>
            {t(`offer.issue.${code}` as MessageKey)}
            {periods.length > 0 && (
              <span className="text-muted">
                {" "}
                {t("offer.hours", {
                  hours: periods.map((n) => String(n - 1).padStart(2, "0")).join(", "),
                })}
              </span>
            )}
          </span>
        </li>
      ))}
    </ul>
  );
}

interface Edits {
  lots: string[];
  min: string;
  max: string;
  note: string;
}

const decimal = (text: string) => (text.trim() === "" ? null : Number(text.replace(",", ".")));
const shown = (value: number | null) => (value === null ? "" : String(value));

/** One version of an offer. A draft can be edited; the caller gives a key per version, so typed
 * values survive a refresh and are dropped with the version. */
export function OfferEditor({ offer, against }: { offer: Offer; against: Offer | undefined }) {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const change = useChangeOffer();
  const approve = useApproveOffer();
  const canEdit = useMe().data?.role !== "viewer" && offer.state === "draft";
  const stored = offer.hours.map((hour) => String(hour.lots));
  const before = canEdit ? unsavedOf<Edits>(`offer-${offer.id}`) : undefined;
  const [lots, setLots] = useState(before?.lots ?? stored);
  const [min, setMin] = useState(before?.min ?? shown(offer.min_price));
  const [max, setMax] = useState(before?.max ?? shown(offer.max_price));
  const [note, setNote] = useState(before?.note ?? offer.note ?? "");

  const changed = lots.map((value, i) => value.trim() !== stored[i]);
  const prices = [decimal(min), decimal(max)] as const;
  const dirty =
    changed.includes(true) ||
    prices[0] !== offer.min_price ||
    prices[1] !== offer.max_price ||
    note.trim() !== (offer.note ?? "");
  useKeepUnsaved<Edits>(`offer-${offer.id}`, { lots, min, max, note }, canEdit && dirty);
  const valid = lots.every(isWhole) && !prices.some((price) => Number.isNaN(price));
  const blocked = offer.issues.some((issue) => issue.level === "error");
  const mwh = lots.map((value) => (isWhole(value) ? Number(value) * MWH_PER_LOT : null));
  const busy = change.isPending || approve.isPending;
  const failed = (error: Error) => toast("fail", explainError(error, t));

  const save = () =>
    change.mutate(
      {
        id: offer.id,
        body: {
          lots: lots.map(Number),
          min_price: prices[0],
          max_price: prices[1],
          note: note.trim() || null,
        },
      },
      { onSuccess: () => toast("ok", t("form.saved")), onError: failed },
    );

  const marked = new Map<number, string>();
  for (const issue of offer.issues) {
    for (const period of issue.periods) {
      marked.set(period, t(`offer.issue.${issue.code}` as MessageKey));
    }
  }
  const other = against?.hours.map((hour) => hour.lots);
  const field = (label: string, value: string, set: (value: string) => void, width: string) => (
    <label className={`text-xs text-muted ${width}`}>
      {label}
      <input
        className={`${INPUT_CLASS} mt-1 text-ink`}
        disabled={!canEdit}
        value={value}
        onChange={(event) => set(event.target.value)}
      />
    </label>
  );

  return (
    <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <Card>
        <div className="flex min-h-14 flex-wrap items-center gap-3 border-b border-line px-4 py-2">
          <h2 className="text-base font-semibold">
            {t("offer.version", { version: offer.version })}
          </h2>
          <StatusBadge status={STATE[offer.state]}>{t(`offer.${offer.state}`)}</StatusBadge>
          <span className="flex-1" />
          {canEdit && (
            <>
              <Button icon={Save} disabled={!dirty || !valid || busy} onClick={save}>
                {t("form.save")}
              </Button>
              <Button
                variant="primary"
                icon={Check}
                disabled={dirty || blocked || busy}
                title={dirty ? t("offer.saveFirst") : undefined}
                onClick={() =>
                  approve.mutate(offer.id, {
                    onSuccess: () => toast("ok", t("offer.approvedNow")),
                    onError: failed,
                  })
                }
              >
                {t("offer.approve")}
              </Button>
            </>
          )}
        </div>
        <div className="flex flex-wrap gap-3 border-b border-line px-4 py-3">
          {field(t("offer.minPrice"), min, setMin, "w-32")}
          {field(t("offer.maxPrice"), max, setMax, "w-32")}
          {field(t("offer.note"), note, setNote, "min-w-40 flex-1")}
        </div>
        <HourGrid
          caption={t("offer.version", { version: offer.version })}
          header={t("offer.lots")}
          values={lots}
          onChange={canEdit ? setLots : undefined}
          onBadPaste={() => toast("fail", t("offer.badPaste"))}
          changed={changed}
          marked={marked}
          columns={[
            { id: "mwh", header: "MWh", values: mwh, digits: 1 },
            {
              id: "forecast",
              header: `${t("nav.forecast")} (MWh)`,
              values: offer.hours.map((hour) => hour.forecast_mwh),
              digits: 2,
            },
            {
              id: "week",
              header: t("offer.lastWeek"),
              values: offer.hours.map((hour) => hour.last_week_mwh),
              digits: 2,
            },
            ...(other
              ? [
                  {
                    id: "other",
                    header: t("offer.versionLots", { version: against!.version }),
                    values: other,
                    digits: 0,
                  },
                  {
                    id: "difference",
                    header: t("offer.differenceLots"),
                    values: lots.map((value, i) =>
                      isWhole(value) ? Number(value) - other[i]! : null,
                    ),
                    digits: 0,
                  },
                ]
              : []),
          ]}
        />
      </Card>
      <div className="flex min-w-0 flex-col gap-4">
        {offer.state === "approved" && <MarketOffer offer={offer} />}
        {offer.state !== "draft" && <Files offer={offer} />}
        {offer.state === "draft" && (
          <Card>
            <h2 className="border-b border-line px-4 py-3 text-base font-semibold">
              {t("offer.checks")}
            </h2>
            <Issues offer={offer} />
          </Card>
        )}
        <Card>
          <TimeSeriesChart
            label={t("offer.offer")}
            provisionalLabel=""
            unit="MWh"
            step="hour"
            digits={2}
            points={offer.hours.map((hour, i) => ({
              start: hour.hour,
              value: mwh[i] ?? null,
              provisional: false,
            }))}
            comparison={
              offer.hours.some((hour) => hour.forecast_mwh !== null)
                ? {
                    label: t("nav.forecast"),
                    values: offer.hours.map((hour) => hour.forecast_mwh),
                  }
                : undefined
            }
          />
          {offer.rounding_mwh !== null && (
            <p className="border-t border-line px-4 py-3 text-muted">
              {t("offer.rounding", { mwh: formatNumber(offer.rounding_mwh, locale, 2) })}
            </p>
          )}
        </Card>
      </div>
    </div>
  );
}
