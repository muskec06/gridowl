// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { PlugZap } from "lucide-react";
import { Link } from "react-router";
import { useMe } from "@/api/auth";
import { type ConnectorAccount, useCollection, useTestConnection } from "@/api/masterData";
import { Button } from "@/components/Button";
import { explain, explainError } from "@/components/RecordForm";
import { type Status, StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { formatDateTime } from "@/lib/format";
import { type Translate, usePreferences } from "@/preferences";
import { CollectionCard } from "./CollectionCard";

/** Health of a connection from its last use. */
function health(account: ConnectorAccount, t: Translate): { status: Status; text: string } {
  const { enabled, last_ok_at: ok, last_error_at: failed, last_error: code } = account;
  if (!enabled) return { status: "info", text: t("conn.off") };
  if (code && failed && (!ok || failed > ok)) {
    return { status: "fail", text: explain({ field: null, code }, t) };
  }
  return ok ? { status: "ok", text: t("conn.works") } : { status: "wait", text: t("conn.never") };
}

export function Connections({ canEdit }: { canEdit: boolean }) {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const test = useTestConnection();
  const operator = useMe().data?.role !== "viewer";

  const run = (account: ConnectorAccount) =>
    test.mutate(account, {
      onSuccess: (meters) =>
        toast(
          "ok",
          account.kind === "aril"
            ? t("conn.ok", { name: account.name, count: meters.length })
            : t("conn.signedIn", { name: account.name }),
        ),
      onError: (error) => toast("fail", `${account.name}: ${explainError(error, t)}`),
    });

  const extra: ColumnDef<ConnectorAccount, unknown>[] = [
    {
      id: "health",
      header: t("conn.state"),
      accessorFn: (account) => health(account, t).text,
      cell: ({ row: { original: account } }) => {
        const { status, text } = health(account, t);
        const at = status === "fail" ? account.last_error_at : account.last_ok_at;
        return (
          <span className="flex items-center gap-2">
            <StatusBadge status={status}>{text}</StatusBadge>
            {at && <span className="text-xs text-muted">{formatDateTime(at, locale)}</span>}
          </span>
        );
      },
    },
  ];
  if (operator) {
    extra.push({
      id: "test",
      header: t("conn.test"),
      meta: { action: true },
      cell: ({ row }) => (
        <Button
          icon={PlugZap}
          className="-my-1.5"
          disabled={test.isPending}
          onClick={() => run(row.original)}
        >
          {t("conn.test")}
        </Button>
      ),
    });
  }
  return <CollectionCard collection="connector-accounts" canEdit={canEdit} extra={extra} />;
}

const DOT: Record<Status, string> = {
  ok: "bg-ok",
  wait: "border border-wait",
  fail: "bg-fail",
  info: "border border-muted",
};

/** One dot per connection in the top bar; a failed one is a square, so colour is not alone. */
export function HealthDots({ onGo }: { onGo?: () => void }) {
  const { t } = usePreferences();
  const accounts = useCollection("connector-accounts").data ?? [];
  const states = accounts.map((account) => ({ account, ...health(account, t) }));
  const broken = states.filter(({ status }) => status === "fail");
  const summary = states.map(({ account, text }) => `${account.name}: ${text}`).join("\n");
  return (
    <Link
      to="/settings?tab=connections"
      title={summary || t("top.connectorsNone")}
      aria-label={`${t("top.connectors")}. ${summary || t("top.connectorsNone")}`}
      onClick={onGo}
      className="flex items-center gap-2 rounded px-2 py-1 text-xs max-md:h-thumb text-muted hover:bg-raised"
    >
      {t("top.connectors")}
      {states.length === 0 && <span className={`h-2 w-2 rounded-full ${DOT.info}`} />}
      {states.map(({ account, status }) => (
        <span
          key={account.id}
          className={`h-2 w-2 ${status === "fail" ? "" : "rounded-full"} ${DOT[status]}`}
        />
      ))}
      {broken.length > 0 && (
        <span className="max-w-48 truncate font-medium text-fail">
          {broken[0]!.account.name}
          {broken.length > 1 && ` +${broken.length - 1}`}
        </span>
      )}
    </Link>
  );
}
