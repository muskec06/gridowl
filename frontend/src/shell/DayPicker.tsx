// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { DateField } from "@/components/DateField";
import { addDays, marketToday, useDeliveryDay } from "@/lib/day";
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
    <fieldset className="flex h-8 items-center rounded border border-line max-md:h-[46px]">
      <legend className="sr-only">{t("day.label")}</legend>
      {quick.map(({ label, value }) => (
        <button
          key={value}
          type="button"
          aria-pressed={day === value}
          onClick={() => setDay(value)}
          className={`h-full border-r border-line px-3 transition-colors first:rounded-l max-md:hidden ${
            day === value ? "bg-accent/[0.12] font-medium text-accent" : "text-muted hover:bg-raised"
          }`}
        >
          {label}
        </button>
      ))}
      <DateField
        aria-label={t("day.pick")}
        value={day}
        onChange={(picked) => picked && setDay(picked)}
        className="h-full"
      />
    </fieldset>
  );
}
