// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useEffect, useState } from "react";
import { formatDateTime } from "@/lib/format";
import { type Translate, usePreferences } from "@/preferences";
import { type Status, StatusBadge } from "./StatusBadge";

const MINUTE = 60_000;
const NEAR = 60 * MINUTE;
const DAY = 24 * 60 * MINUTE;

/** Counts whole minutes: a minute that has begun is still left, one that is over has passed. */
export function countdown(due: Date, now: Date, t: Translate): { status: Status; text: string } {
  const left = due.getTime() - now.getTime();
  const minutes = left > 0 ? Math.ceil(left / MINUTE) : Math.floor(-left / MINUTE);
  const time =
    minutes < 60
      ? t("due.minutes", { minutes })
      : t("due.hours", { hours: Math.floor(minutes / 60), minutes: minutes % 60 });
  if (left <= -DAY) return { status: "fail", text: t("due.missed") };
  if (left <= 0) return { status: "fail", text: t("due.late", { time }) };
  return { status: left <= NEAR ? "wait" : "info", text: t("due.left", { time }) };
}

/** The time, moving on while the page is open. */
export function useNow(): Date {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 15_000);
    return () => clearInterval(timer);
  }, []);
  return now;
}

/** Time left to a cut-off, or how late it is; more than a day ahead its date is enough. */
export function DeadlineChip({ due }: { due: string }) {
  const { t, locale } = usePreferences();
  const now = useNow();
  const at = new Date(due);
  if (at.getTime() - now.getTime() > DAY) {
    return <StatusBadge status="info">{formatDateTime(due, locale)}</StatusBadge>;
  }
  const { status, text } = countdown(at, now, t);
  return <StatusBadge status={status}>{text}</StatusBadge>;
}
