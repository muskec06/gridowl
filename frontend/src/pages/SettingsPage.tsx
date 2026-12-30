// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Settings } from "lucide-react";
import { useMe, useUsers } from "@/api/auth";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import type { MessageKey } from "@/i18n/en";
import { ROLE_LABEL } from "@/i18n/labels";
import { formatDateTime } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card, Page } from "@/shell/Page";

function Users() {
  const { t, locale } = usePreferences();
  const users = useUsers();
  if (users.isPending) return <SkeletonRows rows={3} />;
  if (users.isError) return <ErrorState onRetry={() => void users.refetch()} />;
  const headers: MessageKey[] = ["users.name", "users.email", "users.role", "users.state", "users.since"];
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left">
        <thead className="border-b border-line text-xs text-muted">
          <tr>
            {headers.map((key) => (
              <th key={key} scope="col" className="px-4 py-2 font-medium">
                {t(key)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {users.data.map((user) => (
            <tr key={user.id}>
              <td className="px-4 py-2 font-medium">{user.name}</td>
              <td className="px-4 py-2">{user.email}</td>
              <td className="px-4 py-2">{t(ROLE_LABEL[user.role])}</td>
              <td className="px-4 py-2">
                <StatusBadge status={user.active ? "ok" : "info"}>
                  {t(user.active ? "users.active" : "users.inactive")}
                </StatusBadge>
              </td>
              <td className="px-4 py-2 tabular-nums text-muted">
                {formatDateTime(user.created_at, locale)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function SettingsPage() {
  const { t } = usePreferences();
  const admin = useMe().data?.role === "admin";
  return (
    <Page title={t("nav.settings")}>
      <Card>
        {admin ? (
          <>
            <h2 className="border-b border-line px-4 py-3 text-base font-semibold">
              {t("users.title")}
            </h2>
            <Users />
          </>
        ) : (
          <EmptyState icon={Settings} title={t("page.settings.empty")} text={t("page.settings.hint")} />
        )}
      </Card>
    </Page>
  );
}
