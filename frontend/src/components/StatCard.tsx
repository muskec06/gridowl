// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ReactNode } from "react";
import { Skeleton } from "./Skeleton";

interface StatCardProps {
  label: string;
  value: ReactNode;
  unit?: string;
  note?: ReactNode;
  loading?: boolean;
}

export function StatCard({ label, value, unit, note, loading = false }: StatCardProps) {
  return (
    <div className="rounded border border-line bg-surface p-4 max-md:p-3">
      <div className="text-xs text-muted">{label}</div>
      {loading ? (
        <Skeleton className="mt-2 h-7 w-24" />
      ) : (
        <div className="mt-1 text-xl font-semibold tabular-nums max-md:text-lg">
          {value}
          {unit && <span className="ml-1 text-sm font-normal text-muted">{unit}</span>}
        </div>
      )}
      {note && <div className="mt-1 text-xs text-muted">{note}</div>}
    </div>
  );
}
