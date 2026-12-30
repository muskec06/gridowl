// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useState } from "react";
import {
  type NoticeKey,
  type NoticePreview,
  REASONS,
  type Reason,
  useNoticePreview,
  useSendNotice,
} from "@/api/systemNotice";
import { Drawer } from "@/components/Drawer";
import { ErrorState } from "@/components/ErrorState";
import { INPUT_CLASS } from "@/components/Field";
import { type HourColumn, HourGrid } from "@/components/HourGrid";
import { explainError } from "@/components/RecordForm";
import { Obstacles, TypeToSend } from "@/components/SendConfirm";
import { SkeletonRows } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
import { formatDay } from "@/lib/format";
import { decimals, totalOf } from "@/notices/numbers";
import { usePreferences } from "@/preferences";

function Confirm({ at, seen, onDone }: { at: NoticeKey; seen: NoticePreview; onDone: () => void }) {
  const { t, locale } = usePreferences();
  const mark = locale === "tr" ? "," : ".";
  const toast = useToast();
  const send = useSendNotice();
  const [reason, setReason] = useState<Reason | null>(null);
  const total = totalOf(seen.megawatts);
  const digits = decimals([seen.megawatts, seen.held ?? [], seen.limit ?? [], seen.lacking]);
  const { held, limit } = seen;
  const columns: HourColumn[] = [
    {
      id: "held",
      header: t(held ? "notice.held" : "notice.heldNone"),
      values: held ?? seen.megawatts.map(() => null),
      digits,
      total: held !== null,
    },
  ];
  if (limit) columns.push({ id: "limit", header: t("notice.limit"), values: limit, digits });
  if (seen.lacking.some((mw) => mw > 0)) {
    columns.push({ id: "lacking", header: t("notice.lacking"), values: seen.lacking, digits });
  }
  const go = () =>
    send.mutate(
      { ...at, seen: seen.seen, total_mwh: total, reason },
      {
        onSuccess: ({ notices }) => {
          const last = notices.find((notice) => notice.kind === at.kind)?.last;
          if (last) toast(last.state === "confirmed" ? "ok" : "fail", t(`notice.${last.state}`));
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
      {seen.needs_reason && (
        <label className="block border-b border-line p-4 text-xs text-muted">
          {t("notice.reason")}
          <select
            className={`${INPUT_CLASS} mt-1 text-ink`}
            value={reason ?? ""}
            onChange={(event) => setReason((event.target.value || null) as Reason | null)}
          >
            <option value="">{t("notice.choose")}</option>
            {REASONS.map((name) => (
              <option key={name} value={name}>
                {t(`notice.reason.${name}`)}
              </option>
            ))}
          </select>
        </label>
      )}
      <HourGrid
        caption={t("notice.hours")}
        header={t("notice.new")}
        values={seen.megawatts.map((mw) => mw.toFixed(digits).replace(".", mark))}
        format={{ accept: () => true, read: (text) => Number(text.replace(",", ".")), digits }}
        changed={[]}
        marked={new Map()}
        columns={columns}
      />
      {seen.problems.length === 0 && (
        <TypeToSend
          label="notice.type"
          total={total}
          pending={send.isPending}
          waiting={seen.needs_reason && reason === null}
          onSend={go}
        />
      )}
    </>
  );
}

/** What goes to TPYS, next to what it holds; it goes only after the total was typed. */
export function NoticeDialog({ at, onClose }: { at: NoticeKey; onClose: () => void }) {
  const { t, locale } = usePreferences();
  const query = useNoticePreview(at);
  let content = <SkeletonRows rows={10} />;
  if (query.isError) {
    content = (
      <ErrorState text={explainError(query.error, t)} onRetry={() => void query.refetch()} />
    );
  } else if (query.data) {
    content = (
      <>
        <p className="border-b border-line px-4 py-3">
          <span className="font-semibold">{query.data.unit}</span>
          {` · ${query.data.participant} · ${formatDay(at.day, locale)}`}
          <span className="block text-muted">{t("notice.binding")}</span>
        </p>
        <Confirm at={at} seen={query.data} onDone={onClose} />
      </>
    );
  }
  return (
    <Drawer title={t(`notice.title.${at.kind}`)} width="wide" onClose={onClose}>
      {content}
    </Drawer>
  );
}
