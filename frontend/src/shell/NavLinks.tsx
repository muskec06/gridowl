// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { NavLink, useLocation } from "react-router";
import { usePreferences } from "@/preferences";
import { GROUPS } from "./nav";

interface NavLinksProps {
  /** Icons only. */
  collapsed?: boolean;
  onGo?: () => void;
}

/** The pages in their groups; the delivery day goes along. */
export function NavLinks({ collapsed = false, onGo }: NavLinksProps) {
  const { t } = usePreferences();
  const day = new URLSearchParams(useLocation().search).get("day");
  const search = day ? `?day=${encodeURIComponent(day)}` : "";
  return (
    <>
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
              onClick={onGo}
              title={collapsed ? t(`nav.${key}`) : undefined}
              aria-label={t(`nav.${key}`)}
              className={({ isActive }) =>
                `flex h-9 items-center gap-3 max-md:h-thumb rounded px-3 transition-colors ${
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
    </>
  );
}
