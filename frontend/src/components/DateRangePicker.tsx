// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useState } from "react";
import { isDay, marketToday } from "@/lib/day";
import { DateField } from "./DateField";
import { type DayRange, lastDays } from "@/lib/range";
import { usePreferences } from "@/preferences";

const PRESETS = [7, 30, 90, 365];

interface DateRangePickerProps {
  range: DayRange;
  onChange: (range: DayRange) => void;
}

/** Last 7, 30, 90 or 365 days, or two dates. */
export function DateRangePicker({ range, onChange }: DateRangePickerProps) {
  const { t } = usePreferences();
  // what is typed and cannot be used yet
  const [draft, setDraft] = useState<DayRange | null>(null);
  const { from, to } = range;
  const shown = draft ?? range;
  const today = marketToday();

  const edit = (change: Partial<DayRange>) => {
    const next = { ...shown, ...change };
    const usable = isDay(next.from) && isDay(next.to) && next.from <= next.to;
    setDraft(usable ? null : next);
    if (usable) onChange(next);
  };
  return (
    <div
      role="group"
      aria-label={t("range.label")}
      className="flex h-8 w-fit items-stretch rounded border border-line bg-surface max-md:grid max-md:h-auto max-md:w-full max-md:grid-cols-4"
    >
      {PRESETS.map((days) => {
        const preset = lastDays(days, today);
        const active = preset.from === from && preset.to === to;
        return (
          <button
            key={days}
            type="button"
            aria-pressed={active}
            onClick={() => {
              setDraft(null);
              onChange(preset);
            }}
            className={`border-r border-line px-3 transition-colors first:rounded-l max-md:h-thumb max-md:border-b max-md:px-1 ${
              active ? "bg-accent/[0.12] font-medium text-accent" : "text-muted hover:bg-raised"
            }`}
          >
            {t("range.days", { days })}
          </button>
        );
      })}
      {(["from", "to"] as const).map((end) => (
        <DateField
          key={end}
          aria-label={t(end === "from" ? "range.from" : "range.to")}
          aria-invalid={shown.from > shown.to}
          value={shown[end]}
          onChange={(day) => edit({ [end]: day })}
          className="border-r border-line last:border-0 max-md:col-span-2 max-md:h-[46px]"
        />
      ))}
    </div>
  );
}
