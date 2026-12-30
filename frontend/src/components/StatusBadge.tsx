// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { CircleAlert, CircleCheck, Clock, Info, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

export type Status = "ok" | "wait" | "fail" | "info";

const STYLE: Record<Status, { icon: LucideIcon; className: string }> = {
  ok: { icon: CircleCheck, className: "bg-ok/[0.12] text-ok" },
  wait: { icon: Clock, className: "bg-wait/[0.12] text-wait" },
  fail: { icon: CircleAlert, className: "bg-fail/[0.12] text-fail" },
  info: { icon: Info, className: "bg-info/[0.12] text-info" },
};

/** Status by icon, colour and text together, never by colour alone. */
export function StatusBadge({ status, children }: { status: Status; children: ReactNode }) {
  const { icon: Icon, className } = STYLE[status];
  return (
    <span
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${className}`}
    >
      <Icon size={12} aria-hidden />
      {children}
    </span>
  );
}
