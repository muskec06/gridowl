// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { usePreferences } from "@/preferences";

/** Placeholder of the size of the content that is loading. */
export function Skeleton({ className = "h-4 w-full" }: { className?: string }) {
  return <div aria-hidden className={`animate-pulse rounded bg-raised ${className}`} />;
}

/** Skeleton lines with one announcement for screen readers. */
export function SkeletonRows({ rows = 6 }: { rows?: number }) {
  const { t } = usePreferences();
  return (
    <output className="block space-y-3 p-4">
      <span className="sr-only">{t("state.loading")}</span>
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-5 w-full" />
      ))}
    </output>
  );
}
