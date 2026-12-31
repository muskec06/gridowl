// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";

/** Money that gridowl's offer would have saved or cost, with the word for it. */
export function Saved({ value, digits = 2 }: { value: number | null; digits?: number }) {
  const { t, locale } = usePreferences();
  if (value === null) return "–";
  const nothing = Math.abs(value) < 0.5 / 10 ** digits;
  return (
    <>
      {formatNumber(nothing ? 0 : Math.abs(value), locale, digits)}
      {!nothing && (
        <span className="ml-1 inline-block text-xs font-normal text-muted">
          {t(value > 0 ? "shadow.cheaper" : "shadow.dearer")}
        </span>
      )}
    </>
  );
}
