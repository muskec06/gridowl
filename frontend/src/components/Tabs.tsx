// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useSearchParams } from "react-router";

interface TabsProps {
  label: string;
  tabs: { id: string; label: string }[];
  current: string;
}

/** Tabs kept in the address as ?tab=. */
export function Tabs({ label, tabs, current }: TabsProps) {
  const [, setParams] = useSearchParams();
  const select = (id: string) =>
    setParams((params) => {
      params.set("tab", id);
      return params;
    });
  return (
    <div role="tablist" aria-label={label} className="flex gap-1 border-b border-line">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          role="tab"
          aria-selected={tab.id === current}
          onClick={() => select(tab.id)}
          className={`-mb-px border-b-2 px-3 py-2 transition-colors ${
            tab.id === current
              ? "border-accent font-medium text-accent"
              : "border-transparent text-muted hover:text-ink"
          }`}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}

export function useTab(ids: string[]): string {
  const [params] = useSearchParams();
  const tab = params.get("tab");
  return tab && ids.includes(tab) ? tab : (ids[0] as string);
}
