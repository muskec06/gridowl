// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { CollectionCard } from "@/masterData/CollectionCard";
import { usePreferences } from "@/preferences";
import { Page } from "@/shell/Page";

export function MetersPage() {
  const { t } = usePreferences();
  return (
    <Page title={t("nav.meters")}>
      <CollectionCard collection="meters" linkTo={(id) => `/meters/${id}`} />
    </Page>
  );
}
