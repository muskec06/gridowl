// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { CalendarDays, Search } from "lucide-react";
import { type KeyboardEvent, useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { useModal } from "@/components/useModal";
import { addDays, isDay, marketToday } from "@/lib/day";
import { formatDay } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { PAGES } from "./nav";

const pad = (part: string | undefined) => (part ?? "").padStart(2, "0");

/** "15.01.2027", "15.1" and "2027-01-15" → 2027-01-15; a day without a year is this year's. */
export function parseDay(text: string, today: string): string | null {
  const trimmed = text.trim();
  if (isDay(trimmed)) return trimmed;
  const match = /^(\d{1,2})[./](\d{1,2})(?:[./](\d{4}))?\.?$/.exec(trimmed);
  if (!match) return null;
  const day = `${match[3] ?? today.slice(0, 4)}-${pad(match[2])}-${pad(match[1])}`;
  return isDay(day) ? day : null;
}

function Palette({ onClose }: { onClose: () => void }) {
  const { t, locale } = usePreferences();
  const navigate = useNavigate();
  const { pathname, search } = useLocation();
  const dialog = useModal(onClose);
  const [text, setText] = useState("");
  const [active, setActive] = useState(0);

  const day = new URLSearchParams(search).get("day");
  const keepDay = day ? `?day=${day}` : "";
  const today = marketToday();
  const typedDay = parseDay(text, today);
  const lower = text.trim().toLocaleLowerCase(locale);
  const toDay = (value: string, label: string) => ({
    key: value,
    icon: CalendarDays,
    label: `${label} · ${formatDay(value, locale)}`,
    run: () => navigate(`${pathname}?day=${value}`),
  });
  const items = typedDay
    ? [toDay(typedDay, t("palette.goToDay"))]
    : [
        ...PAGES.map(({ key, path, icon }) => ({
          key: key as string,
          icon,
          label: t(`nav.${key}`),
          run: () => navigate(`${path}${keepDay}`),
        })),
        toDay(today, t("day.today")),
        toDay(addDays(today, 1), t("day.tomorrow")),
      ].filter((item) => item.label.toLocaleLowerCase(locale).includes(lower));
  const index = Math.min(active, items.length - 1);

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "ArrowDown") setActive(Math.min(index + 1, items.length - 1));
    else if (event.key === "ArrowUp") setActive(Math.max(index - 1, 0));
    else if (event.key === "Enter") {
      const chosen = items[index];
      if (!chosen) return;
      onClose();
      void chosen.run();
    } else return;
    event.preventDefault();
  };

  return (
    <dialog
      ref={dialog}
      aria-label={t("palette.title")}
      className="mx-auto mt-24 w-[520px] rounded border border-line bg-surface p-0 text-ink backdrop:bg-canvas/70"
    >
      <div className="flex items-center gap-2 border-b border-line px-3">
        <Search size={16} aria-hidden className="text-muted" />
        <input
          role="combobox"
          aria-expanded
          aria-controls="palette-list"
          aria-activedescendant={items[index] && `palette-${items[index].key}`}
          aria-label={t("palette.title")}
          placeholder={t("palette.placeholder")}
          value={text}
          onChange={(event) => {
            setText(event.target.value);
            setActive(0);
          }}
          onKeyDown={onKeyDown}
          className="h-11 flex-1 bg-transparent outline-none placeholder:text-muted"
        />
      </div>
      <div id="palette-list" role="listbox" className="max-h-80 overflow-y-auto p-1">
        {items.map(({ key, icon: Icon, label, run }, i) => (
          <button
            key={key}
            id={`palette-${key}`}
            type="button"
            role="option"
            aria-selected={i === index}
            tabIndex={-1}
            onMouseMove={() => setActive(i)}
            onClick={() => {
              onClose();
              void run();
            }}
            className={`flex h-9 w-full items-center gap-3 rounded px-3 text-left ${i === index ? "bg-accent/[0.12] text-accent" : ""}`}
          >
            <Icon size={16} aria-hidden />
            {label}
          </button>
        ))}
        {items.length === 0 && <p className="px-3 py-4 text-muted">{t("table.noMatch")}</p>}
      </div>
    </dialog>
  );
}

/** Opens with Ctrl+K or Cmd+K anywhere in the app. */
export function CommandPalette() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const onKey = (event: globalThis.KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen((current) => !current);
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);
  return open ? <Palette onClose={() => setOpen(false)} /> : null;
}
