// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Compass } from "lucide-react";
import { Link } from "react-router";
import { EmptyState } from "@/components/EmptyState";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

export function NotFoundPage() {
  const { t } = usePreferences();
  return (
    <Card>
      <EmptyState
        icon={Compass}
        title={t("state.notFoundTitle")}
        text={t("state.notFoundText")}
        action={
          <Link to="/" className="font-medium text-accent hover:underline">
            {t("state.goToday")}
          </Link>
        }
      />
    </Card>
  );
}
