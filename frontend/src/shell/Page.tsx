// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { type ReactNode, useEffect } from "react";
import { usePreferences } from "@/preferences";

interface PageProps {
  title: string;
  subtitle?: string;
  back?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}

/** Heading, actions and content width that every page shares. */
export function Page({ title, subtitle, back, actions, children }: PageProps) {
  const { t } = usePreferences();
  useEffect(() => {
    document.title = `${title} · ${t("app.name")}`;
  }, [title, t]);
  return (
    <div className="mx-auto flex max-w-[1680px] flex-col gap-4 *:min-w-0">
      <div className="flex min-h-9 flex-wrap items-end justify-between gap-3">
        <div>
          {back}
          <h1 className="text-lg font-semibold">{title}</h1>
          {subtitle && <p className="text-muted">{subtitle}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      {children}
    </div>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <section className={`rounded border border-line bg-surface ${className}`}>{children}</section>
  );
}
