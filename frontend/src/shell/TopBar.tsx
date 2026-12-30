// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Building2, CircleUser, Languages, LogOut, Moon, Sun } from "lucide-react";
import { useLogout, useMe } from "@/api/auth";
import { useHealth } from "@/api/client";
import { Button, IconButton } from "@/components/Button";
import { Menu } from "@/components/Menu";
import { ROLE_LABEL } from "@/i18n/labels";
import { usePreferences } from "@/preferences";
import { DayPicker } from "./DayPicker";

export function TopBar() {
  const { t, locale, setLocale, theme, setTheme } = usePreferences();
  const me = useMe().data;
  const logout = useLogout();
  const health = useHealth();
  return (
    <header className="flex h-12 shrink-0 items-center gap-4 border-b border-line bg-surface px-4">
      <div className="flex min-w-0 items-center gap-2 text-muted" title={t("top.organization")}>
        <Building2 size={16} aria-hidden className="shrink-0" />
        <span className="truncate">{me?.organization.name}</span>
      </div>
      <DayPicker />
      <div className="flex-1" />
      <div
        className="flex items-center gap-2 text-xs text-muted"
        title={t("top.connectorsNone")}
      >
        <span aria-hidden className="h-2 w-2 rounded-full border border-muted" />
        {t("top.connectors")}
      </div>
      <div className="flex items-center gap-1">
        <IconButton
          icon={Languages}
          label={t("top.languageSwitch")}
          onClick={() => setLocale(locale === "tr" ? "en" : "tr")}
        />
        <IconButton
          icon={theme === "dark" ? Sun : Moon}
          label={theme === "dark" ? t("top.themeLight") : t("top.themeDark")}
          onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
        />
        <Menu icon={CircleUser} label={t("top.user")}>
          {() => (
            <div className="px-3 py-2">
              <div className="truncate font-medium">{me?.name}</div>
              <div className="truncate text-xs text-muted">
                {me && `${me.email} · ${t(ROLE_LABEL[me.role])}`}
              </div>
              <div className={`mt-1 text-xs ${health.isError ? "text-fail" : "text-muted"}`}>
                {health.data
                  ? t("top.version", { version: health.data.version })
                  : health.isError
                    ? t("top.versionUnknown")
                    : t("state.loading")}
              </div>
              <Button
                icon={LogOut}
                className="mt-3 w-full"
                disabled={logout.isPending}
                onClick={() => logout.mutate()}
              >
                {t("login.out")}
              </Button>
            </div>
          )}
        </Menu>
      </div>
    </header>
  );
}
