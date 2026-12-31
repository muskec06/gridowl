// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { People } from "@/account/People";
import { Rules } from "@/account/Rules";
import { useMe } from "@/api/auth";
import type { CollectionName } from "@/api/masterData";
import { Tabs, useTab } from "@/components/Tabs";
import { Gateways } from "@/field/Gateways";
import { CollectionCard } from "@/masterData/CollectionCard";
import { Connections } from "@/masterData/Connections";
import { Holidays } from "@/masterData/Holidays";
import { Sites } from "@/masterData/Sites";
import { COLLECTIONS } from "@/masterData/collections";
import { Choices } from "@/notify/Choices";
import { usePreferences } from "@/preferences";
import { AuditLog } from "@/system/AuditLog";
import { MarketParameters } from "@/system/MarketParameters";
import { SystemState } from "@/system/SystemState";
import { Page } from "@/shell/Page";

const MASTER_DATA: CollectionName[] = ["plants", "settlement-units", "memberships", "parties", "sites"];

export function SettingsPage() {
  const { t } = usePreferences();
  const me = useMe().data;
  const admin = me?.role === "admin";
  const tabs = [
    ...MASTER_DATA.map((name) => ({ id: name as string, label: t(COLLECTIONS[name].title) })),
    { id: "holidays", label: t("holiday.title") },
    { id: "connections", label: t("conn.title") },
    { id: "gateways", label: t("field.title") },
    { id: "notifications", label: t("notify.title") },
    ...(admin ? [{ id: "users", label: t("users.title") }, { id: "audit", label: t("audit.title") }] : []),
    ...(me?.host ? [{ id: "parameters", label: t("parameter.title") }, { id: "system", label: t("system.title") }] : []),
  ];
  const tab = useTab(tabs.map(({ id }) => id));
  return (
    <Page title={t("nav.settings")}>
      <Tabs label={t("nav.settings")} tabs={tabs} current={tab} />
      {tab === "users" ? (
        <div className="space-y-4">
          <People />
          <Rules />
        </div>
      ) : tab === "audit" ? (
        <AuditLog />
      ) : tab === "parameters" ? (
        <MarketParameters />
      ) : tab === "system" ? (
        <SystemState />
      ) : tab === "connections" ? (
        <Connections canEdit={admin} />
      ) : tab === "gateways" ? (
        <Gateways canEdit={admin} />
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
