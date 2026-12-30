// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { EmptyState } from "@/components/EmptyState";
import { useDeliveryDay } from "@/lib/day";
import { formatDay } from "@/lib/format";
import { usePreferences } from "@/preferences";
import type { PAGES } from "@/shell/nav";
import { Card, Page } from "@/shell/Page";

/** A page of the menu whose content comes in a later phase. */
export function PlaceholderPage({ page }: { page: (typeof PAGES)[number] }) {
  const { t, locale } = usePreferences();
  const [day] = useDeliveryDay();
  const daily = page.key !== "settings" && page.key !== "jobs";
  return (
    <Page title={t(`nav.${page.key}`)} subtitle={daily ? formatDay(day, locale) : undefined}>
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
