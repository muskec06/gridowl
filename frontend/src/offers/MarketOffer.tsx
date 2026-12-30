// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { RefreshCw, Send } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import { type Sending, useCheckMarket, useMarketStatus } from "@/api/marketOffer";
import type { Offer } from "@/api/offers";
import { Button } from "@/components/Button";
import { explain, explainError } from "@/components/RecordForm";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { marketToday } from "@/lib/day";
import { formatDateTime } from "@/lib/format";
import { SendDialog } from "@/offers/SendDialog";
import { SENDING_LOOK } from "@/offers/sendingLook";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

function Outcome({ last, offer }: { last: Sending; offer: Offer }) {
  const { t, locale } = usePreferences();
  const { status, label } = SENDING_LOOK[last.state];
  const older = last.state === "confirmed" && !last.offer_ids.includes(offer.id);
  return (
    <div className="space-y-1">
      <StatusBadge status={older ? "wait" : status}>{t(older ? "send.older" : label)}</StatusBadge>
      {last.error && <p>{explain({ field: null, code: last.error }, t)}</p>}
      {last.message && <p className="break-words text-muted">{last.message}</p>}
      <p className="text-muted">
        {t(last.transaction ? "send.by" : "send.found", {
          name: last.started_by ?? "–",
          at: formatDateTime(last.started_at, locale),
        })}
        {last.market_version !== null &&
          ` · ${t("send.marketVersion", { version: last.market_version })}`}
      </p>
      {last.transaction && (
        <p className="break-all text-xs text-muted">
          {t("send.transaction", { id: last.transaction })}
        </p>
      )}
    </div>
  );
}

/** The participant's offer at the market, seen from an approved version. */
export function MarketOffer({ offer }: { offer: Offer }) {
  const { t } = usePreferences();
  const toast = useToast();
  const at = { settlement_unit_id: offer.settlement_unit_id, day: offer.day };
  const status = useMarketStatus(at);
  const check = useCheckMarket();
  const [open, setOpen] = useState(false);
  const operator = useMe().data?.role !== "viewer";
  if (!status.data?.mode) return null; // files are the way then
  const { mode, last } = status.data;

  return (
    <Card>
      <h2 className="border-b border-line px-4 py-3 text-base font-semibold">{t("send.card")}</h2>
      <div className="space-y-3 p-4">
        {last ? (
          <Outcome last={last} offer={offer} />
        ) : (
          <p className="text-muted">{t("send.none")}</p>
        )}
        {operator && (
          <div className="flex flex-wrap gap-2">
            {mode === "approve" && offer.day > marketToday() && (
              <Button variant="primary" icon={Send} onClick={() => setOpen(true)}>
                {t("send.open")}
              </Button>
            )}
            <Button
              icon={RefreshCw}
              disabled={check.isPending}
              onClick={() =>
                check.mutate(at, {
                  onSuccess: (found) => toast("ok", t(found.last ? "send.checked" : "send.absent")),
                  onError: (error) => toast("fail", explainError(error, t)),
                })
              }
            >
              {t("send.check")}
            </Button>
          </div>
        )}
        {mode === "prepare" && <p className="text-muted">{t("send.prepareOnly")}</p>}
      </div>
      {open && <SendDialog at={at} onClose={() => setOpen(false)} />}
    </Card>
  );
}
