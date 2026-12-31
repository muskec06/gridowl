// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Clock } from "lucide-react";
import { Link } from "react-router";
import { useCollection } from "@/api/masterData";
import { useMeterStatus } from "@/api/readings";
import { formatDateTime } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

/** Meters whose readings are overdue; nothing at all when none is. */
export function LateMeters() {
  const { t, locale } = usePreferences();
  const status = useMeterStatus();
  const meters = useCollection("meters");
  const late = (status.data ?? []).filter((row) => row.late);
  if (!late.length || !meters.data) return null;
  return (
    <Card>
      <h2 className="flex items-center gap-2 border-b border-line px-4 py-3 text-base font-semibold">
        <Clock size={16} className="text-wait" aria-hidden />
        {t("late.title", { count: late.length })}
      </h2>
      <ul className="grid grid-cols-1 gap-x-8 gap-y-2 px-4 py-3 lg:grid-cols-2">
        {late.map(({ meter_id: id, since }) => (
          <li key={id} className="flex max-w-xl justify-between gap-4">
            <Link to={`/meters/${id}`} className="min-w-0 truncate text-accent hover:underline">
              {meters.data.find((meter) => meter.id === id)?.name}
            </Link>
            <span className="whitespace-nowrap tabular-nums text-muted">
              {since ? t("late.since", { time: formatDateTime(since, locale) }) : t("late.never")}
            </span>
          </li>
        ))}
      </ul>
    </Card>
  );
}
