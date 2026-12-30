// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Link } from "react-router";
import { useNotices } from "@/api/systemNotice";
import { StatusBadge } from "@/components/StatusBadge";
import { addDays, marketToday } from "@/lib/day";
import { formatDay } from "@/lib/format";
import { usePreferences } from "@/preferences";

interface DayProps {
  plantId: number;
  unitId: number;
  day: string;
  basis: string;
}

function OnDay({ plantId, unitId, day, basis }: DayProps) {
  const { t, locale } = usePreferences();
  const { data } = useNotices({ settlement_unit_id: unitId, day }, basis);
  const eak = data?.notices.find((notice) => notice.kind === "availability");
  if (!data?.mode || eak?.last?.state !== "confirmed" || eak.current) return null;
  return (
    <p className="flex flex-wrap items-center gap-2">
      <StatusBadge status="wait">{t("offer.warning")}</StatusBadge>
      <span>{t("notice.outdated", { day: formatDay(day, locale) })}</span>
      <Link className="text-accent hover:underline" to={`/generation/${plantId}/plan?day=${day}`}>
        {t("notice.update")}
      </Link>
    </p>
  );
}

/** Says when the outages no longer fit the EAK that TPYS holds for today or tomorrow. */
export function OutdatedAvailability(props: Omit<DayProps, "day">) {
  const today = marketToday();
  return [today, addDays(today, 1)].map((day) => <OnDay key={day} day={day} {...props} />);
}
