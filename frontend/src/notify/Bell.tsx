// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Bell as BellIcon, Check, CircleAlert, CircleCheck, Clock } from "lucide-react";
import { Link } from "react-router";
import { type Kind, type Notification, useMarkRead, useNotifications } from "@/api/notifications";
import { Button } from "@/components/Button";
import { ErrorState } from "@/components/ErrorState";
import { Menu } from "@/components/Menu";
import { SkeletonRows } from "@/components/Skeleton";
import { en, type MessageKey } from "@/i18n/en";
import { formatDate, formatDateTime, formatMonth } from "@/lib/format";
import { type Translate, usePreferences } from "@/preferences";

const LOOK: Record<Kind, { icon: typeof Clock; colour: string }> = {
  forecast_ready: { icon: CircleCheck, colour: "text-ok" },
  forecast_fallback: { icon: Clock, colour: "text-wait" },
  readings_late: { icon: Clock, colour: "text-wait" },
  job_failed: { icon: CircleAlert, colour: "text-fail" },
  offer_due: { icon: CircleAlert, colour: "text-fail" },
  send_trouble: { icon: CircleAlert, colour: "text-fail" },
  notice_trouble: { icon: CircleAlert, colour: "text-fail" },
  eak_outdated: { icon: Clock, colour: "text-wait" },
  settlement_changed: { icon: Clock, colour: "text-wait" },
  field_differs: { icon: Clock, colour: "text-wait" },
  left_schedule: { icon: Clock, colour: "text-wait" },
  invoice_due: { icon: Clock, colour: "text-wait" },
  collateral_short: { icon: CircleAlert, colour: "text-fail" },
  job_late: { icon: CircleAlert, colour: "text-fail" },
  source_silent: { icon: CircleAlert, colour: "text-fail" },
  disk_full: { icon: CircleAlert, colour: "text-fail" },
  backup_late: { icon: CircleAlert, colour: "text-fail" },
};

/** Where the matter is dealt with. */
export function placeOf({ kind, data }: Notification): string {
  const unitDay = `?day=${data.day}&unit=${data.unit_id}`;
  switch (kind) {
    case "readings_late":
      return "/meters";
    case "job_failed":
      return "/jobs";
    case "offer_due":
      return `/offers${unitDay}`;
    case "notice_trouble":
    case "eak_outdated":
      return data.plant_id
        ? `/generation/${data.plant_id}/plan?day=${data.day}`
        : `/offers${unitDay}`;
    case "settlement_changed":
      return `/settlement?month=${data.month}.${data.party_id}`;
    case "field_differs":
      return "/settings?tab=gateways";
    case "left_schedule":
      return `/imbalance?day=${data.day}`;
    case "invoice_due":
    case "collateral_short":
      return "/payments";
    case "job_late":
      return "/jobs";
    case "source_silent":
      return data.source ? "/settings?tab=system" : "/settings?tab=connections";
    case "disk_full":
    case "backup_late":
      return "/settings?tab=system";
    case "send_trouble":
      return `/offers?day=${data.day}`;
    default:
      return `/forecast${unitDay}`;
  }
}

function detail({ data }: Notification, t: Translate, locale: "tr" | "en"): string {
  if (data.count !== undefined) return t("notify.meters", { count: data.count });
  if (data.jobs !== undefined) return t("notify.jobs", { count: data.jobs });
  if (data.source) return t(`system.source.${data.source}` as MessageKey);
  if (data.job) {
    const key = `job.${data.job}`;
    return key in en ? t(key as MessageKey) : data.job;
  }
  if (data.month) {
    const [year, month] = data.month.split("-").map(Number) as [number, number];
    return `${data.unit} · ${formatMonth(year, month, locale)}`;
  }
  return [data.unit, data.day && formatDate(data.day, locale)].filter(Boolean).join(" · ");
}

function Item({ item, onOpen }: { item: Notification; onOpen: () => void }) {
  const { t, locale } = usePreferences();
  const { icon: Icon, colour } = LOOK[item.kind];
  const isNew = item.read_at === null;
  return (
    <li>
      <Link
        to={placeOf(item)}
        onClick={onOpen}
        className={`flex gap-3 rounded px-3 py-2 hover:bg-raised ${isNew ? "" : "opacity-70"}`}
      >
        <Icon size={16} aria-hidden className={`mt-0.5 shrink-0 ${colour}`} />
        <span className="min-w-0 flex-1">
          <span className={`block ${isNew ? "font-semibold" : ""}`}>
            {t(`notify.${item.kind}`)}
            {isNew && <span className="sr-only">{` (${t("notify.new")})`}</span>}
          </span>
          <span className="block truncate text-xs text-muted">{detail(item, t, locale)}</span>
          <span className="block text-xs tabular-nums text-muted">
            {formatDateTime(item.created_at, locale)}
          </span>
        </span>
      </Link>
    </li>
  );
}

function List({ close }: { close: () => void }) {
  const { t } = usePreferences();
  const query = useNotifications();
  const read = useMarkRead();
  if (query.isPending) return <SkeletonRows rows={3} />;
  if (query.isError) return <ErrorState onRetry={() => void query.refetch()} />;
  const { items, unread } = query.data;
  if (!items[0]) return <p className="px-3 py-6 text-center text-muted">{t("notify.empty")}</p>;
  const newest = items[0].id;
  return (
    <>
      <ul className="max-h-96 overflow-y-auto">
        {items.map((item) => (
          <Item key={item.id} item={item} onOpen={close} />
        ))}
      </ul>
      {unread > 0 && (
        <div className="border-t border-line p-2">
          <Button
            icon={Check}
            className="w-full"
            disabled={read.isPending}
            onClick={() => read.mutate(newest)}
          >
            {t("notify.markRead")}
          </Button>
        </div>
      )}
    </>
  );
}

/** The news of the last two weeks, in the top bar. */
export function Bell() {
  const { t } = usePreferences();
  const unread = useNotifications().data?.unread ?? 0;
  const label = unread > 0 ? t("notify.unread", { count: unread }) : t("notify.title");
  return (
    <Menu icon={BellIcon} label={label} badge={unread} wide>
      {(close) => (
        <>
          <div className="flex items-center justify-between px-3 py-2">
            <h2 className="font-semibold">{t("notify.title")}</h2>
            <Link
              to="/settings?tab=notifications"
              onClick={close}
              className="text-xs text-accent hover:underline"
            >
              {t("nav.settings")}
            </Link>
          </div>
          <List close={close} />
        </>
      )}
    </Menu>
  );
}
