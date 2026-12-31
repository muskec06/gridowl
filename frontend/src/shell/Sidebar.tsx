// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { useState } from "react";
import { IconButton } from "@/components/Button";
import { usePreferences } from "@/preferences";
import { NavLinks } from "./NavLinks";

export function Sidebar() {
  const { t } = usePreferences();
  const [collapsed, setCollapsed] = useState(
    () => localStorage.getItem("gridowl.sidebar") === "collapsed",
  );

  const toggle = () => {
    localStorage.setItem("gridowl.sidebar", collapsed ? "open" : "collapsed");
    setCollapsed(!collapsed);
  };

  return (
    <aside
      className={`flex shrink-0 flex-col border-r max-md:hidden border-line bg-surface transition-[width] ${collapsed ? "w-14" : "w-52"}`}
    >
      <div className="flex h-12 items-center gap-2 border-b border-line px-3.5">
        <img src="/favicon.svg" alt="" width={24} height={24} />
        {!collapsed && <span className="text-base font-semibold">{t("app.name")}</span>}
      </div>
      <nav aria-label={t("nav.label")} className="flex-1 overflow-y-auto p-2">
        <NavLinks collapsed={collapsed} />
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
