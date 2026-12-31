// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { useState } from "react";
import { NavLink, useLocation } from "react-router";
import { IconButton } from "@/components/Button";
import { usePreferences } from "@/preferences";
import { GROUPS } from "./nav";

export function Sidebar() {
  const { t } = usePreferences();
  const [collapsed, setCollapsed] = useState(
    () => localStorage.getItem("gridowl.sidebar") === "collapsed",
  );
  const day = new URLSearchParams(useLocation().search).get("day");
  const search = day ? `?day=${encodeURIComponent(day)}` : "";

  const toggle = () => {
    localStorage.setItem("gridowl.sidebar", collapsed ? "open" : "collapsed");
    setCollapsed(!collapsed);
  };

  return (
    <aside
      className={`flex shrink-0 flex-col border-r border-line bg-surface transition-[width] ${collapsed ? "w-14" : "w-52"}`}
    >
      <div className="flex h-12 items-center gap-2 border-b border-line px-3.5">
        <img src="/favicon.svg" alt="" width={24} height={24} />
        {!collapsed && <span className="text-base font-semibold">{t("app.name")}</span>}
      </div>
      <nav aria-label={t("nav.label")} className="flex-1 overflow-y-auto p-2">
        {GROUPS.map(({ key: group, pages }, n) => (
          <div
            key={group}
            role="group"
            aria-label={t(`nav.group.${group}`)}
            className={`space-y-1 ${n > 0 ? "mt-3 border-t border-line pt-3" : ""}`}
          >
            {!collapsed && (
              <p aria-hidden className="px-3 pb-1 text-xs text-muted">
                {t(`nav.group.${group}`)}
              </p>
            )}
            {pages.map(({ key, path, icon: Icon }) => (
              <NavLink
                key={key}
                to={{ pathname: path, search }}
                end={path === "/"}
                title={collapsed ? t(`nav.${key}`) : undefined}
                aria-label={t(`nav.${key}`)}
                className={({ isActive }) =>
                  `flex h-9 items-center gap-3 rounded px-3 transition-colors ${
                    isActive
                      ? "bg-accent/[0.12] font-medium text-accent"
                      : "text-muted hover:bg-raised hover:text-ink"
                  }`
                }
              >
                <Icon size={16} aria-hidden className="shrink-0" />
                {!collapsed && t(`nav.${key}`)}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div className="border-t border-line p-2">
        <IconButton
          icon={collapsed ? PanelLeftOpen : PanelLeftClose}
          label={collapsed ? t("nav.expand") : t("nav.collapse")}
          className="ml-1"
          onClick={toggle}
        />
      </div>
    </aside>
  );
}
