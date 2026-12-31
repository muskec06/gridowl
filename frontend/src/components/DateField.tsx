// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { CalendarDays } from "lucide-react";
import { type InputHTMLAttributes, useEffect, useId, useRef, useState } from "react";
import { parseClock, parseDay } from "@/lib/dayText";
import { formatDate, formatDay } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Calendar } from "./Calendar";

const HEIGHT = 380; // of the calendar, to choose the side with room

interface DateFieldProps extends Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "value" | "onChange" | "type"
> {
  /** YYYY-MM-DD, or empty. */
  value: string;
  onChange: (day: string) => void;
  /** Look of the box around the field and its button. */
  className?: string;
}

/** A day in the language of the app, not of the browser: typed, or picked from a calendar. */
export function DateField({ value, onChange, name, className = "", ...rest }: DateFieldProps) {
  const { t, locale } = usePreferences();
  // what is being typed, as long as it belongs to the value that was there
  const [draft, setDraft] = useState<{ text: string; over: string } | null>(null);
  const [open, setOpen] = useState(false);
  const [place, setPlace] = useState({ left: 0, top: 0 });
  const box = useRef<HTMLSpanElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const id = useId();
  const typed = draft && (draft.over === value || parseDay(draft.text) === value) ? draft : null;
  const wrong = typed !== null && typed.text.trim() !== "" && parseDay(typed.text) === null;
  const { disabled, "aria-invalid": invalid } = rest;

  useEffect(() => {
    input.current?.setCustomValidity(wrong ? t("day.invalid") : "");
  }, [wrong, t]);

  const change = (text: string) => {
    setDraft({ text, over: value });
    const day = text.trim() === "" ? "" : parseDay(text);
    if (day !== null && day !== value) onChange(day);
  };
  const put = () => {
    const field = box.current!.getBoundingClientRect();
    const below = field.bottom + HEIGHT < window.innerHeight || field.top < HEIGHT;
    setPlace({
      left: Math.max(8, Math.min(field.left, window.innerWidth - 296)),
      top: below ? field.bottom + 4 : field.top - HEIGHT,
    });
  };
  return (
    <span ref={box} className={`inline-flex items-center ${className}`}>
      <input
        {...rest}
        ref={input}
        type="text"
        inputMode="numeric"
        autoComplete="off"
        placeholder={t("day.format")}
        title={value ? formatDay(value, locale) : undefined}
        aria-invalid={wrong || invalid}
        value={typed ? typed.text : value ? formatDate(value, locale) : ""}
        onChange={(event) => change(event.target.value)}
        onBlur={() => !wrong && setDraft(null)}
        className="h-full w-28 min-w-0 flex-1 bg-transparent pl-2 tabular-nums placeholder:text-muted aria-[invalid=true]:text-fail"
      />
      {name && <input type="hidden" name={name} value={value} />}
      <button
        type="button"
        popoverTarget={id}
        disabled={disabled}
        aria-label={t("day.calendar")}
        title={t("day.calendar")}
        className="flex h-full items-center px-2 text-muted hover:text-ink max-md:min-w-thumb max-md:justify-center"
      >
        <CalendarDays size={16} aria-hidden />
      </button>
      <div
        ref={panel}
        id={id}
        popover="auto"
        onBeforeToggle={(event) => event.newState === "open" && put()}
        onToggle={(event) => setOpen(event.newState === "open")}
        style={{ ...place, position: "fixed" }}
        className="m-0 rounded border border-line bg-surface p-0 text-ink shadow-lg"
      >
        {open && (
          <Calendar
            value={value}
            onPick={(day) => {
              setDraft(null);
              onChange(day);
              panel.current?.hidePopover();
            }}
          />
        )}
      </div>
    </span>
  );
}

const BOX = "h-9 max-md:h-[46px] w-full rounded border border-line bg-canvas";

interface FormDateProps {
  id: string;
  name: string;
  /** YYYY-MM-DD, with THH:MM behind it when there is a clock. */
  initial: string;
  clock?: boolean;
  required?: boolean;
  "aria-invalid"?: boolean;
  "aria-describedby"?: string;
}

/** The same for a form that reads its fields when it is sent. */
export function FormDate({ initial, clock = false, name, ...rest }: FormDateProps) {
  const { t } = usePreferences();
  const [day, setDay] = useState(initial.slice(0, 10));
  const [time, setTime] = useState(initial.slice(11));
  if (!clock) return <DateField {...rest} name={name} value={day} onChange={setDay} className={BOX} />;
  return (
    <span className="flex gap-2">
      <DateField
        {...rest}
        required={rest.required || time !== ""}
        value={day}
        onChange={setDay}
        className={BOX}
      />
      <ClockField
        label={t("day.clock")}
        required={day !== ""}
        value={time}
        onChange={setTime}
        className={`${BOX} max-w-24 px-3 tabular-nums`}
      />
      <input type="hidden" name={name} value={day && parseClock(time) ? `${day}T${parseClock(time)}` : ""} />
    </span>
  );
}

export const CLOCK_PATTERN = "([01]?\\d|2[0-3])[:.]?[0-5]\\d";

interface ClockFieldProps {
  label: string;
  value: string;
  onChange: (text: string) => void;
  required: boolean;
  className: string;
}

function ClockField({ label, value, onChange, required, className }: ClockFieldProps) {
  const { t } = usePreferences();
  return (
    <input
      type="text"
      inputMode="numeric"
      aria-label={label}
      placeholder={t("day.clockFormat")}
      pattern={CLOCK_PATTERN}
      title={t("day.clockFormat")}
      required={required}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className={className}
    />
  );
}
