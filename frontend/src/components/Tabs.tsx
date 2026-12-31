// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useEffect, useRef } from "react";
import { useSearchParams } from "react-router";

interface TabsProps {
  label: string;
  tabs: { id: string; label: string }[];
  current: string;
}

/** Tabs kept in the address as ?tab=. */
export function Tabs({ label, tabs, current }: TabsProps) {
  const [, setParams] = useSearchParams();
  const list = useRef<HTMLDivElement>(null);
  const at = tabs.findIndex(({ id }) => id === current);
  // where the tabs do not fit, the chosen one is moved into sight
  useEffect(() => {
    const box = list.current;
    const tab = box?.children[at] as HTMLElement | undefined;
    if (!box || !tab) return;
    box.scrollLeft = tab.offsetLeft - box.offsetLeft - (box.clientWidth - tab.offsetWidth) / 2;
  }, [at]);
  const select = (id: string) =>
    setParams((params) => {
      params.set("tab", id);
      return params;
    });
  return (
    <div
      ref={list}
      role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto overflow-y-hidden border-b border-line">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          role="tab"
          aria-selected={tab.id === current}
          onClick={() => select(tab.id)}
          className={`-mb-px shrink-0 border-b-2 px-3 py-2 max-md:py-3 transition-colors ${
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
