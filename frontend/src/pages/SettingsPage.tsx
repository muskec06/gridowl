// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { Users as UsersIcon } from "lucide-react";
import { type User, useMe, useUsers } from "@/api/auth";
import type { CollectionName } from "@/api/masterData";
import { DataTable } from "@/components/DataTable";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { Tabs, useTab } from "@/components/Tabs";
import { ROLE_LABEL } from "@/i18n/labels";
import { formatDateTime } from "@/lib/format";
import { CollectionCard } from "@/masterData/CollectionCard";
import { Connections } from "@/masterData/Connections";
import { Holidays } from "@/masterData/Holidays";
import { Sites } from "@/masterData/Sites";
import { COLLECTIONS } from "@/masterData/collections";
import { Choices } from "@/notify/Choices";
import { usePreferences } from "@/preferences";
import { AuditLog } from "@/system/AuditLog";
import { SystemState } from "@/system/SystemState";
import { Card, Page } from "@/shell/Page";

function Users() {
  const { t, locale } = usePreferences();
  const users = useUsers();
  if (users.isPending) return <SkeletonRows rows={3} />;
  if (users.isError) return <ErrorState onRetry={() => void users.refetch()} />;
  const columns: ColumnDef<User, unknown>[] = [
    { id: "name", header: t("users.name"), accessorKey: "name" },
    { id: "email", header: t("users.email"), accessorKey: "email" },
    { id: "role", header: t("users.role"), accessorFn: (user) => t(ROLE_LABEL[user.role]) },
    {
      id: "active",
      header: t("users.state"),
      accessorFn: (user) => t(user.active ? "users.active" : "users.inactive"),
      cell: ({ row, getValue }) => (
        <StatusBadge status={row.original.active ? "ok" : "info"}>{String(getValue())}</StatusBadge>
      ),
    },
    {
      id: "since",
      header: t("users.since"),
      accessorKey: "created_at",
      cell: ({ row }) => formatDateTime(row.original.created_at, locale),
    },
  ];
  return (
    <DataTable
      name="users"
      rows={users.data}
      columns={columns}
      rowId={(user) => String(user.id)}
      empty={<EmptyState icon={UsersIcon} title={t("md.empty")} text={t("page.settings.hint")} />}
    />
  );
}

const MASTER_DATA: CollectionName[] = ["plants", "settlement-units", "memberships", "parties", "sites"];

export function SettingsPage() {
  const { t } = usePreferences();
  const me = useMe().data;
  const admin = me?.role === "admin";
  const tabs = [
    ...MASTER_DATA.map((name) => ({ id: name as string, label: t(COLLECTIONS[name].title) })),
    { id: "holidays", label: t("holiday.title") },
    { id: "connections", label: t("conn.title") },
    { id: "notifications", label: t("notify.title") },
    ...(admin ? [{ id: "users", label: t("users.title") }, { id: "audit", label: t("audit.title") }] : []),
    ...(me?.host ? [{ id: "system", label: t("system.title") }] : []),
  ];
  const tab = useTab(tabs.map(({ id }) => id));
  return (
    <Page title={t("nav.settings")}>
      <Tabs label={t("nav.settings")} tabs={tabs} current={tab} />
      {tab === "users" ? (
        <Card>
          <h2 className="border-b border-line px-4 py-4 text-base font-semibold">
            {t("users.title")}
          </h2>
          <Users />
        </Card>
      ) : tab === "audit" ? (
        <AuditLog />
      ) : tab === "system" ? (
        <SystemState />
      ) : tab === "connections" ? (
        <Connections canEdit={admin} />
      ) : tab === "notifications" ? (
        <Choices />
      ) : tab === "holidays" ? (
        <Holidays />
      ) : tab === "sites" ? (
        <Sites />
      ) : (
        <CollectionCard key={tab} collection={tab as CollectionName} />
      )}
    </Page>
  );
}
