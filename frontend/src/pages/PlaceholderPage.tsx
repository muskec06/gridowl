// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { EmptyState } from "@/components/EmptyState";
import { useDeliveryDay } from "@/lib/day";
import { formatDay } from "@/lib/format";
import { usePreferences } from "@/preferences";
import type { LucideIcon } from "lucide-react";
import type { PageKey } from "@/shell/nav";
import { Card, Page } from "@/shell/Page";

/** Pages of the menu that are not built yet. */
export type PlannedKey = Exclude<
  PageKey,
  "forecast" | "generation" | "jobs" | "meters" | "offers" | "settings" | "today"
>;

/** A page of the menu whose content comes in a later phase. */
export function PlaceholderPage({ page }: { page: { key: PlannedKey; icon: LucideIcon } }) {
  const { t, locale } = usePreferences();
  const [day] = useDeliveryDay();
  return (
    <Page title={t(`nav.${page.key}`)} subtitle={formatDay(day, locale)}>
      <Card>
        <EmptyState
          icon={page.icon}
          title={t(`page.${page.key}.empty`)}
          text={t(`page.${page.key}.hint`)}
        />
      </Card>
    </Page>
  );
}
