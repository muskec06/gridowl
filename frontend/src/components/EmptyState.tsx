// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  text: string;
  action?: ReactNode;
}

export function EmptyState({ icon: Icon, title, text, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center gap-1 px-6 py-16 text-center">
      <Icon size={24} aria-hidden className="mb-2 text-muted" />
      <h2 className="text-base font-semibold">{title}</h2>
      <p className="max-w-md text-muted">{text}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
