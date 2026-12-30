// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { addDays, isDay, marketToday, useDeliveryDay } from "@/lib/day";
import { usePreferences } from "@/preferences";

/** Delivery day of the whole app: today, tomorrow or a picked date. */
export function DayPicker() {
  const { t } = usePreferences();
  const [day, setDay] = useDeliveryDay();
  const today = marketToday();
  const quick = [
    { label: t("day.today"), value: today },
    { label: t("day.tomorrow"), value: addDays(today, 1) },
  ];
  return (
    <fieldset className="flex h-8 items-center rounded border border-line">
      <legend className="sr-only">{t("day.label")}</legend>
      {quick.map(({ label, value }) => (
        <button
          key={value}
          type="button"
          aria-pressed={day === value}
          onClick={() => setDay(value)}
          className={`h-full border-r border-line px-3 transition-colors first:rounded-l ${
            day === value ? "bg-accent/[0.12] font-medium text-accent" : "text-muted hover:bg-raised"
          }`}
        >
          {label}
        </button>
      ))}
      <input
        type="date"
        aria-label={t("day.pick")}
        value={day}
        onChange={(event) => isDay(event.target.value) && setDay(event.target.value)}
        className="h-full rounded-r bg-transparent px-2 tabular-nums"
      />
    </fieldset>
  );
}
