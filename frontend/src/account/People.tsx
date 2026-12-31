// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { Copy, Link2, Pencil, ShieldOff, UserPlus, Users as UsersIcon } from "lucide-react";
import { useState } from "react";
import {
  type Person,
  type User,
  useInvite,
  useMe,
  useSavePerson,
  useUsers,
  welcomeLink,
} from "@/api/auth";
import { useResetSecondFactor } from "@/api/secondFactor";
import { Button, IconButton } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { Drawer } from "@/components/Drawer";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { explainError, RecordForm } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { ROLE_LABEL } from "@/i18n/labels";
import { formatDateTime } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

/** The link is shown once: gridowl keeps only a hash of it. */
function LinkDrawer({ token, onClose }: { token: string; onClose: () => void }) {
  const { t } = usePreferences();
  const toast = useToast();
  const link = welcomeLink(token);
  const copy = async () => {
    await navigator.clipboard.writeText(link);
    toast("ok", t("users.copied"));
  };
  return (
    <Drawer title={t("users.link")} onClose={onClose}>
      <div className="space-y-3 p-4">
        <p className="text-muted">{t("users.linkHint")}</p>
        <input
          readOnly
          aria-label={t("users.link")}
          value={link}
          onFocus={(event) => event.target.select()}
          className="h-9 w-full rounded border border-line bg-raised px-3 font-mono text-xs"
        />
        {/* a page without https has no clipboard; the field can be copied by hand */}
        {navigator.clipboard && (
          <Button variant="primary" icon={Copy} onClick={() => void copy()}>
            {t("users.copy")}
          </Button>
        )}
      </div>
    </Drawer>
  );
}

interface FormProps {
  person: User | null;
  onClose: () => void;
  onLink: (token: string) => void;
}

function PersonDrawer({ person, onClose, onLink }: FormProps) {
  const { t } = usePreferences();
  const toast = useToast();
  const save = useSavePerson();
  const own = useMe().data?.id === person?.id;
  const roles = (["admin", "operator", "viewer"] as const).map((role) => ({
    value: role,
    label: t(ROLE_LABEL[role]),
  }));
  return (
    <Drawer title={t(person ? "users.change" : "users.invite")} onClose={onClose}>
      <RecordForm
        fields={[
          { name: "name", label: t("users.name"), type: "text", required: true },
          ...(person
            ? []
            : [{ name: "email", label: t("users.email"), type: "text" as const, required: true }]),
          ...(own
            ? []
            : [
                {
                  name: "role",
                  label: t("users.role"),
                  type: "select" as const,
                  required: true,
                  options: roles,
                  hint: t("users.roleHint"),
                },
              ]),
          ...(person && !own
            ? [
                {
                  name: "active",
                  label: t("users.active"),
                  type: "check" as const,
                  hint: t("users.activeHint"),
                },
              ]
            : []),
        ]}
        initial={person ? { ...person } : { role: "operator" }}
        submitLabel={person ? undefined : t("users.invite")}
        pending={save.isPending}
        error={save.error}
        onCancel={onClose}
        onSubmit={(values) =>
          save.mutate(
            { active: true, ...person, ...values, id: person?.id ?? null } as Person & {
              id: number | null;
            },
            {
              onSuccess: (token) => {
                onClose();
                if (token) onLink(token);
                else toast("ok", t("form.saved"));
              },
            },
          )
        }
      />
    </Drawer>
  );
}

function LostPhone({ person, onClose }: { person: User; onClose: () => void }) {
  const { t } = usePreferences();
  const toast = useToast();
  const reset = useResetSecondFactor();
  const off = () =>
    reset.mutate(person.id, {
      onSuccess: () => {
        toast("ok", t("second.isOff"));
        onClose();
      },
      onError: (error) => toast("fail", explainError(error, t)),
    });
  return (
    <Drawer title={t("second.title")} onClose={onClose}>
      <div className="space-y-4 p-4">
        <p>{t("second.resetAsk", { name: person.name })}</p>
        <div className="flex gap-2">
          <Button variant="primary" disabled={reset.isPending} onClick={off}>
            {t("second.off")}
          </Button>
          <Button onClick={onClose}>{t("form.cancel")}</Button>
        </div>
      </div>
    </Drawer>
  );
}

function State({ person }: { person: User }) {
  const { t } = usePreferences();
  if (!person.active) return <StatusBadge status="info">{t("users.inactive")}</StatusBadge>;
  if (person.invited) return <StatusBadge status="wait">{t("users.invited")}</StatusBadge>;
  return <StatusBadge status="ok">{t("users.active")}</StatusBadge>;
}

export function People() {
  const { t, locale } = usePreferences();
  const users = useUsers();
  const invite = useInvite();
  const me = useMe().data;
  const [lost, setLost] = useState<User | null>(null);
  const toast = useToast();
  const [open, setOpen] = useState<User | "new" | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const again = (person: User) =>
    invite.mutate(person.id, {
      onSuccess: setToken,
      onError: (error) => toast("fail", explainError(error, t)),
    });
  const columns: ColumnDef<User, unknown>[] = [
    { id: "name", header: t("users.name"), accessorKey: "name" },
    { id: "email", header: t("users.email"), accessorKey: "email" },
    { id: "role", header: t("users.role"), accessorFn: (user) => t(ROLE_LABEL[user.role]) },
    {
      id: "active",
      header: t("users.state"),
      accessorFn: (user) =>
        t(user.active ? (user.invited ? "users.invited" : "users.active") : "users.inactive"),
      cell: ({ row }) => <State person={row.original} />,
    },
    {
      id: "second",
      header: t("second.title"),
      accessorFn: (user) => t(user.second_factor ? "second.stateOn" : "second.stateOff"),
    },
    {
      id: "since",
      header: t("users.since"),
      accessorKey: "created_at",
      cell: ({ row }) => formatDateTime(row.original.created_at, locale),
    },
    {
      id: "edit",
      header: t("form.edit"),
      meta: { action: true },
      cell: ({ row }) => (
        <span className="flex justify-end gap-1">
          {row.original.active && (
            <IconButton
              icon={Link2}
              label={t("users.newLink")}
              className="-my-1.5"
              onClick={() => again(row.original)}
            />
          )}
          {row.original.second_factor && row.original.id !== me?.id && (
            <IconButton
              icon={ShieldOff}
              label={t("second.reset")}
              className="-my-1.5"
              onClick={() => setLost(row.original)}
            />
          )}
          <IconButton
            icon={Pencil}
            label={t("form.edit")}
            className="-my-1.5"
            onClick={() => setOpen(row.original)}
          />
        </span>
      ),
    },
  ];
  let content = <SkeletonRows rows={3} />;
  if (users.isError) content = <ErrorState onRetry={() => void users.refetch()} />;
  else if (users.data) {
    content = (
      <DataTable
        name="users"
        rows={users.data}
        columns={columns}
        rowId={(user) => String(user.id)}
        empty={<EmptyState icon={UsersIcon} title={t("md.empty")} text={t("page.settings.hint")} />}
      />
    );
  }
  return (
    <Card>
      <div className="flex min-h-14 items-center justify-between border-b border-line px-4 py-2">
        <h2 className="text-base font-semibold">{t("users.title")}</h2>
        <Button variant="primary" icon={UserPlus} onClick={() => setOpen("new")}>
          {t("users.invite")}
        </Button>
      </div>
      {content}
      {open && (
        <PersonDrawer
          person={open === "new" ? null : open}
          onClose={() => setOpen(null)}
          onLink={setToken}
        />
      )}
      {lost && <LostPhone person={lost} onClose={() => setLost(null)} />}
      {token && <LinkDrawer token={token} onClose={() => setToken(null)} />}
    </Card>
  );
}
