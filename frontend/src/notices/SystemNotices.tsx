// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { RefreshCw, Send } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import type { UnitDayKey } from "@/api/marketOffer";
import { type Notice, type NoticeKind, useCheckNotice, useNotices } from "@/api/systemNotice";
import { Button } from "@/components/Button";
import { explain, explainError } from "@/components/RecordForm";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { marketToday } from "@/lib/day";
import { formatDateTime } from "@/lib/format";
import { NoticeDialog } from "@/notices/NoticeDialog";
import { SENDING_LOOK } from "@/offers/sendingLook";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

function Outcome({ notice: { last, current } }: { notice: Notice }) {
  const { t, locale } = usePreferences();
  if (!last) return <p className="text-muted">{t("send.none")}</p>;
  const older = last.state === "confirmed" && !current;
  const at = formatDateTime(last.found ? (last.checked_at ?? last.started_at) : last.started_at, locale);
  return (
    <div className="space-y-1">
      <StatusBadge status={older ? "wait" : SENDING_LOOK[last.state].status}>
        {t(older ? "notice.older" : `notice.${last.state}`)}
      </StatusBadge>
      {last.error && <p>{explain({ field: null, code: last.error }, t)}</p>}
      {last.message && <p className="break-words text-muted">{last.message}</p>}
      {last.explanation && <p className="break-words">{last.explanation}</p>}
      <p className="text-muted">
        {last.found ? t("notice.found", { at }) : t("send.by", { name: last.started_by ?? "–", at })}
      </p>
    </div>
  );
}

/** An EAK that TPYS holds can still change during the day. */
const mayStillSend = (day: string, { kind, last }: Notice) =>
  day > marketToday() || (day === marketToday() && kind === "availability" && last !== null);

/** KGÜP and EAK of a unit at TPYS. Shows nothing while files are the only way. */
export function SystemNotices({ at, basis }: { at: UnitDayKey; basis: string }) {
  const { t } = usePreferences();
  const toast = useToast();
  const status = useNotices(at, basis);
  const check = useCheckNotice();
  const [open, setOpen] = useState<NoticeKind | null>(null);
  const operator = useMe().data?.role !== "viewer";
  if (!status.data?.mode || status.data.notices.length === 0) return null;
  const { mode, notices } = status.data;

  return (
    <Card>
      <h2 className="border-b border-line px-4 py-3 text-base font-semibold">{t("notice.card")}</h2>
      <ul>
        {notices.map((notice) => {
          const { kind } = notice;
          const name = t(`notice.${kind}`);
          return (
            <li
              key={kind}
              className="flex flex-wrap items-start gap-x-6 gap-y-3 border-b border-line/60 p-4 last:border-b-0"
            >
              <h3 className="w-40 font-medium">{name}</h3>
              <div className="min-w-56 flex-1">
                <Outcome notice={notice} />
              </div>
              {operator && (
                <div className="flex flex-wrap gap-2">
                  {mode === "approve" && mayStillSend(at.day, notice) && (
                    <Button variant="primary" icon={Send} onClick={() => setOpen(kind)}>
                      {t("notice.open", { name })}
                    </Button>
                  )}
                  <Button
                    icon={RefreshCw}
                    aria-label={`${t("notice.check")}: ${name}`}
                    disabled={check.isPending}
                    onClick={() =>
                      check.mutate(
                        { ...at, kind },
                        {
                          onSuccess: () => toast("ok", t("notice.checked")),
                          onError: (error) => toast("fail", explainError(error, t)),
                        },
                      )
                    }
                  >
                    {t("notice.check")}
                  </Button>
                </div>
              )}
            </li>
          );
        })}
      </ul>
      {mode === "prepare" && (
        <p className="border-t border-line px-4 py-3 text-muted">{t("send.prepareOnly")}</p>
      )}
      {open && <NoticeDialog at={{ ...at, kind: open }} onClose={() => setOpen(null)} />}
    </Card>
  );
}
