// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { createContext, type ReactNode, useContext, useLayoutEffect, useEffect, useMemo, useState } from "react";
import { en, type MessageKey } from "./i18n/en";
import { tr } from "./i18n/tr";

export type Locale = "tr" | "en";
export type Theme = "light" | "dark";
export type Translate = (key: MessageKey, values?: Record<string, string | number>) => string;

interface Preferences {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  theme: Theme;
  setTheme: (theme: Theme) => void;
  t: Translate;
}

const MESSAGES = { tr, en };
const Context = createContext<Preferences | null>(null);

/** True when this browser already had a language choice when the app started. */
export const HAD_STORED_LOCALE = localStorage.getItem("gridowl.locale") !== null;

function useStored<T extends string>(key: string, allowed: readonly T[], fallback: T) {
  const [value, setValue] = useState<T>(() => {
    const stored = localStorage.getItem(key) as T | null;
    return stored && allowed.includes(stored) ? stored : fallback;
  });
  useEffect(() => localStorage.setItem(key, value), [key, value]);
  return [value, setValue] as const;
}

export function translate(locale: Locale): Translate {
  return (key, values = {}) =>
    MESSAGES[locale][key].replace(/\{(\w+)\}/g, (whole, name: string) =>
      name in values ? String(values[name]) : whole,
    );
}

/** Language and theme, kept in this browser. */
export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useStored<Locale>("gridowl.locale", ["tr", "en"], "tr");
  const [theme, setTheme] = useStored<Theme>("gridowl.theme", ["light", "dark"], "dark");

  // before the effects of the page, which read colours of the theme
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.lang = locale;
  }, [theme, locale]);

  const value = useMemo(
    () => ({ locale, setLocale, theme, setTheme, t: translate(locale) }),
    [locale, setLocale, theme, setTheme],
  );
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function usePreferences(): Preferences {
  const value = useContext(Context);
  if (!value) throw new Error("PreferencesProvider is missing");
  return value;
}
