// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Copy, KeyRound, Pencil, Plus, RadioTower, ShieldOff } from "lucide-react";
import { useState } from "react";
import {
  type Gateway,
  type GatewayKey,
  useGateways,
  useNewKey,
  useSaveGateway,
  useWithdrawKey,
} from "@/api/gateways";
import { useCollection } from "@/api/masterData";
import { Button, IconButton } from "@/components/Button";
import { Drawer } from "@/components/Drawer";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { explainError, RecordForm } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { type Status, StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { formatDateTime, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";
import { Channels } from "./Channels";
import { DayPairs } from "./DayPairs";

const ADDRESS = "/api/field/v1/readings";
const SILENT_MS = 60 * 60_000;

function KeyDrawer({ secret, onClose }: { secret: string; onClose: () => void }) {
  const { t } = usePreferences();
  const toast = useToast();
  const lines = [
    [t("field.address"), `${window.location.origin}${ADDRESS}`],
    [t("field.key"), secret],
  ] as const;
  const copy = async (text: string) => {
    await navigator.clipboard.writeText(text);
    toast("ok", t("field.copied"));
  };
  return (
    <Drawer title={t("field.key")} onClose={onClose}>
      <div className="space-y-4 p-4">
        <p className="text-muted">{t("field.keyHint")}</p>
        {lines.map(([label, text]) => (
          <div key={label}>
            <div className="mb-1 text-xs text-muted">{label}</div>
            <div className="flex gap-2">
              <input
                readOnly
                aria-label={label}
                value={text}
                onFocus={(event) => event.target.select()}
                className="h-9 w-full rounded border border-line bg-raised px-3 font-mono text-xs"
              />
              {/* a page without https has no clipboard; the field can be copied by hand */}
              {navigator.clipboard && (
                <IconButton
                  icon={Copy}
                  label={`${t("field.copy")}: ${label}`}
                  onClick={() => void copy(text)}
                />
              )}
            </div>
          </div>
        ))}
      </div>
    </Drawer>
  );
}

function GatewayDrawer(props: {
  gateway: Gateway | null;
  onClose: () => void;
  onKey: (key: string) => void;
}) {
  const { gateway, onClose, onKey } = props;
  const { t } = usePreferences();
  const toast = useToast();
  const save = useSaveGateway();
  const sites = useCollection("sites").data ?? [];
  return (
    <Drawer title={t(gateway ? "field.change" : "field.add")} onClose={onClose}>
      <RecordForm
        fields={[
          { name: "name", label: t("field.gatewayName"), type: "text", required: true },
          {
            name: "site_id",
            label: t("field.site"),
            type: "select",
            required: true,
            hint: sites.length ? undefined : t("field.noSite"),
            options: sites.map(({ id, name }) => ({ value: id, label: name })),
          },
        ]}
        initial={gateway ? { ...gateway } : {}}
        pending={save.isPending}
        error={save.error}
        onCancel={onClose}
        onSubmit={({ name, site_id }) =>
          save.mutate(
            { id: gateway?.id ?? null, body: { name: String(name), site_id: Number(site_id) } },
            {
              onSuccess: (saved) => {
                onClose();
                if ("key" in saved) onKey(saved.key);
                else toast("ok", t("form.saved"));
              },
            },
          )
        }
      />
    </Drawer>
  );
}

/** Ends the key in use, so it is asked for once more. */
function KeyChange(props: {
  gateway: Gateway;
  withdraw: boolean;
  onClose: () => void;
  onKey: (key: string) => void;
}) {
  const { gateway, withdraw, onClose, onKey } = props;
  const { t } = usePreferences();
  const toast = useToast();
  const renew = useNewKey();
  const end = useWithdrawKey();
  const failed = (error: Error) => toast("fail", explainError(error, t));
  const run = () =>
    withdraw
      ? end.mutate(gateway.id, { onSuccess: onClose, onError: failed })
      : renew.mutate(gateway.id, {
          onSuccess: ({ key }: GatewayKey) => {
            onClose();
            onKey(key);
          },
          onError: failed,
        });
  const title = t(withdraw ? "field.withdraw" : "field.newKey");
  return (
    <Drawer title={title} onClose={onClose}>
      <div className="space-y-4 p-4">
        <p>{t(withdraw ? "field.withdrawText" : "field.newKeyText", { name: gateway.name })}</p>
        <Button variant="primary" disabled={renew.isPending || end.isPending} onClick={run}>
          {title}
        </Button>
      </div>
    </Drawer>
  );
}

function useGatewayState() {
  const { t, locale } = usePreferences();
  return (row: Gateway): { status: Status; text: string } => {
    if (!row.has_key) return { status: "info", text: t("field.noKey") };
    if (!row.last_seen_at) return { status: "wait", text: t("field.never") };
    if (row.clock_wrong) {
      const minutes = formatNumber(Math.abs(row.clock_off_seconds! / 60), locale, 0);
      const key = row.clock_off_seconds! > 0 ? "field.clockAhead" : "field.clockBehind";
      return { status: "fail", text: t(key, { minutes }) };
    }
    if (Date.now() - Date.parse(row.last_seen_at) > SILENT_MS) {
      return { status: "fail", text: t("field.silent") };
    }
    return { status: "ok", text: t("field.sends") };
  };
}

type Open =
  | { what: "edit"; gateway: Gateway | null }
  | { what: "renew" | "withdraw"; gateway: Gateway };

/** Devices on site that send readings, their keys and what their values mean. */
export function Gateways({ canEdit }: { canEdit: boolean }) {
  const { t, locale } = usePreferences();
  const query = useGateways();
  const sites = new Map((useCollection("sites").data ?? []).map(({ id, name }) => [id, name]));
  const state = useGatewayState();
  const [open, setOpen] = useState<Open | null>(null);
  const [secret, setSecret] = useState<string | null>(null);
  const close = () => setOpen(null);
  const add = canEdit && (
    <Button variant="primary" icon={Plus} onClick={() => setOpen({ what: "edit", gateway: null })}>
      {t("field.add")}
    </Button>
  );

  let content = (
    <Card>
      <SkeletonRows rows={6} />
    </Card>
  );
  if (query.isError) {
    content = (
      <Card>
        <ErrorState onRetry={() => void query.refetch()} />
      </Card>
    );
  } else if (query.data?.length === 0) {
    content = (
      <Card>
        <EmptyState icon={RadioTower} title={t("field.none")} text={t("field.noneHint")} action={add} />
      </Card>
    );
  } else if (query.data) {
    content = (
      <>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="max-w-prose text-muted">{t("field.intro")}</p>
          {add}
        </div>
        {query.data.map((row) => {
          const { status, text } = state(row);
          return (
            <Card key={row.id}>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line px-4 py-2">
                <h2 className="font-medium">{row.name}</h2>
                <span className="text-muted">{sites.get(row.site_id)}</span>
                <StatusBadge status={status}>{text}</StatusBadge>
                {row.last_seen_at && (
                  <span className="text-xs text-muted">
                    {t("field.seen", { at: formatDateTime(row.last_seen_at, locale) })}
                  </span>
                )}
                <span className="flex-1" />
                {canEdit && (
                  <span className="flex">
                    <IconButton
                      icon={Pencil}
                      label={`${t("field.change")}: ${row.name}`}
                      onClick={() => setOpen({ what: "edit", gateway: row })}
                    />
                    <IconButton
                      icon={KeyRound}
                      label={`${t("field.newKey")}: ${row.name}`}
                      onClick={() => setOpen({ what: "renew", gateway: row })}
                    />
                    <IconButton
                      icon={ShieldOff}
                      label={`${t("field.withdraw")}: ${row.name}`}
                      disabled={!row.has_key}
                      onClick={() => setOpen({ what: "withdraw", gateway: row })}
                    />
                  </span>
                )}
              </div>
              <Channels gateway={row} />
            </Card>
          );
        })}
        <DayPairs />
      </>
    );
  }
  return (
    <div className="space-y-4">
      {content}
      {open?.what === "edit" && (
        <GatewayDrawer gateway={open.gateway} onClose={close} onKey={setSecret} />
      )}
      {(open?.what === "renew" || open?.what === "withdraw") && (
        <KeyChange
          gateway={open.gateway}
          withdraw={open.what === "withdraw"}
          onClose={close}
          onKey={setSecret}
        />
      )}
      {secret && <KeyDrawer secret={secret} onClose={() => setSecret(null)} />}
    </div>
  );
}
