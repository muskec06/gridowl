// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { ChevronLeft, ChevronRight } from "lucide-react";
import { type KeyboardEvent, useEffect, useRef, useState } from "react";
import { useHolidays } from "@/api/holidays";
import type { MessageKey } from "@/i18n/en";
import { addDays, marketToday } from "@/lib/day";
import { addMonths, monthGrid, step } from "@/lib/dayText";
import { formatDay, formatMonth, formatWeekday } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { IconButton } from "./Button";

/** One month to pick a day from. Arrows go by day and week, PageUp and PageDown by month. */
export function Calendar({ value, onPick }: { value: string; onPick: (day: string) => void }) {
  const { t, locale } = usePreferences();
  const today = marketToday();
  const [at, setAt] = useState(value || today);
  const current = useRef<HTMLButtonElement>(null);
  const [year, month] = at.split("-").map(Number) as [number, number];
  // the weeks of January and December reach into the year beside
  const beside = month === 1 ? year - 1 : month === 12 ? year + 1 : year;
  const holidays = [useHolidays(year), useHolidays(beside)].flatMap(({ data }) => data?.days ?? []);
  const special = new Map(
    holidays
      .filter(({ type }) => type !== "normal")
      .map(({ day, name, code }) => [day, name ?? (code ? t(`holiday.${code}` as MessageKey) : "")]),
  );
  const follow = useRef(true); // the month buttons keep the focus, the keys take it along
  useEffect(() => {
    if (follow.current) current.current?.focus();
  });
  const turn = (months: number) => {
    follow.current = false;
    setAt(addMonths(at, months));
  };

  const onKey = (event: KeyboardEvent) => {
    const next = step(event.key, at);
    if (!next) return;
    event.preventDefault();
    follow.current = true;
    setAt(next);
  };
  const days = monthGrid(at);
  return (
    <div className="w-72 p-3">
      <div className="flex items-center">
        <IconButton
          icon={ChevronLeft}
          label={t("day.previousMonth")}
          onClick={() => turn(-1)}
        />
        <p aria-live="polite" className="flex-1 text-center font-medium">
          {formatMonth(year, month, locale)}
        </p>
        <IconButton
          icon={ChevronRight}
          label={t("day.nextMonth")}
          onClick={() => turn(1)}
        />
      </div>
      <div aria-hidden className="mt-2 grid grid-cols-7 text-center text-xs text-muted">
        {days.slice(0, 7).map((day) => (
          <span key={day}>{formatWeekday(day, locale)}</span>
        ))}
      </div>
      <div role="group" aria-label={t("day.pick")} className="mt-1 grid grid-cols-7">
        {days.map((day) => {
          const name = special.get(day);
          const picked = day === value;
          return (
            <button
              key={day}
              ref={day === at ? current : undefined}
              type="button"
              tabIndex={day === at ? 0 : -1}
              aria-label={[formatDay(day, locale), name].filter(Boolean).join(", ")}
              title={name || undefined}
              aria-current={day === today ? "date" : undefined}
              aria-pressed={picked}
              onKeyDown={onKey}
              onClick={() => onPick(day)}
              className={`relative h-9 rounded tabular-nums ${
                picked
                  ? "bg-accent font-medium text-on-accent"
                  : `hover:bg-raised ${day.slice(0, 7) === at.slice(0, 7) ? "" : "text-muted"}`
              } ${day === today ? "ring-1 ring-inset ring-accent" : ""}`}
            >
              {Number(day.slice(8))}
              {special.has(day) && (
                <span
                  aria-hidden
                  className={`absolute bottom-1 left-1/2 h-1 w-1 -translate-x-1/2 rounded-full ${
                    picked ? "bg-on-accent" : "bg-wait"
                  }`}
                />
              )}
            </button>
          );
        })}
      </div>
      <div className="mt-2 flex items-center gap-3 border-t border-line pt-2 text-xs">
        {[
          { label: t("day.today"), day: today },
          { label: t("day.tomorrow"), day: addDays(today, 1) },
        ].map(({ label, day }) => (
          <button
            key={day}
            type="button"
            className="text-accent hover:underline"
            onClick={() => onPick(day)}
          >
            {label}
          </button>
        ))}
        <span className="ml-auto flex items-center gap-1.5 text-muted">
          <span aria-hidden className="h-1 w-1 rounded-full bg-wait" />
          {t("day.special")}
        </span>
      </div>
    </div>
  );
}
