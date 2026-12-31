// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { MessageKey } from "@/i18n/en";
import { formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";

/** The word for below and for above zero. */
const WORDS = {
  money: ["word.toPay", "word.toReceive"],
  gap: ["word.against", "word.inFavour"],
  imbalance: ["word.short", "word.over"],
} satisfies Record<string, [MessageKey, MessageKey]>;

interface SignedProps {
  value: number | null | undefined;
  digits?: number;
  kind?: keyof typeof WORDS;
  /** Between the number and the word, in running text. */
  unit?: string;
}

/** A number without its sign and the word that says what the sign meant. */
export function Signed({ value, digits = 2, kind = "money", unit }: SignedProps) {
  const { t, locale } = usePreferences();
  if (value == null) return "–";
  const nothing = Math.abs(value) < 0.5 / 10 ** digits;
  return (
    <>
      {formatNumber(nothing ? 0 : Math.abs(value), locale, digits)}
      {unit && ` ${unit}`}
      {!nothing && (
        <span className="ml-1 inline-block text-xs font-normal text-muted">{t(WORDS[kind][value < 0 ? 0 : 1])}</span>
      )}
    </>
  );
}
