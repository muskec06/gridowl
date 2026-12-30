// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { FileSpreadsheet } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import { Button } from "@/components/Button";
import { CollectionCard } from "@/masterData/CollectionCard";
import { ImportDrawer } from "@/meters/ImportDrawer";
import { LateMeters } from "@/meters/LateMeters";
import { usePreferences } from "@/preferences";
import { Page } from "@/shell/Page";

export function MetersPage() {
  const { t } = usePreferences();
  const canEdit = useMe().data?.role !== "viewer";
  const [importing, setImporting] = useState(false);
  return (
    <Page
      title={t("nav.meters")}
      actions={
        canEdit && (
          <Button icon={FileSpreadsheet} onClick={() => setImporting(true)}>
            {t("import.title")}
          </Button>
        )
      }
    >
      <LateMeters />
      <CollectionCard collection="meters" linkTo={(id) => `/meters/${id}`} />
      {importing && <ImportDrawer onClose={() => setImporting(false)} />}
    </Page>
  );
}
