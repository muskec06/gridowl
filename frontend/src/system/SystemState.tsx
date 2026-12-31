// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ReactNode } from "react";
import { type System, useSystem } from "@/api/system";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { StatCard } from "@/components/StatCard";
import { type Status, StatusBadge } from "@/components/StatusBadge";
import { en, type MessageKey } from "@/i18n/en";
import { formatDateTime, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";
import { BackupCard } from "./BackupCard";

const GB = 1024 ** 3;

function Rows({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card>
      <h2 className="border-b border-line px-4 py-3 text-base font-semibold">{title}</h2>
      <ul className="divide-y divide-line">{children}</ul>
    </Card>
  );
}

function Row({ name, note, status, text }: { name: string; note?: string; status: Status; text: string }) {
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2.5">
      <span className="min-w-0 flex-1">{name}</span>
      {note && <span className="text-muted tabular-nums">{note}</span>}
      <StatusBadge status={status}>{text}</StatusBadge>
    </li>
  );
}

function Content({ data }: { data: System }) {
  const { t, locale } = usePreferences();
  const partName = (part: string) => {
    const key = `system.part.${part}`;
    return key in en ? t(key as MessageKey) : part;
  };
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label={t("system.version")}
          value={data.version}
          note={t("system.since", { at: formatDateTime(data.started_at, locale) })}
        />
        {data.disks.map((disk) => (
          <StatCard
            key={`${disk.total}`}
            label={t("system.disk")}
            value={formatNumber(disk.free / GB, locale, 1)}
            unit="GB"
            note={
              <span className={disk.tight ? "text-fail" : ""}>
                {t(disk.tight ? "system.diskTight" : "system.diskOf", {
                  total: formatNumber(disk.total / GB, locale, 0),
                })}
              </span>
            }
          />
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Rows title={t("system.parts")}>
          {Object.entries(data.parts).map(([part, alive]) => (
            <Row
              key={part}
              name={partName(part)}
              status={alive ? "ok" : "fail"}
              text={t(alive ? "system.works" : "system.stopped")}
            />
          ))}
          <Row
            name={t("system.mail")}
            status={data.mail ? "ok" : "info"}
            text={t(data.mail ? "system.setUp" : "system.notSetUp")}
          />
        </Rows>
        <Rows title={t("system.sources")}>
          {data.sources.map(({ name, on, newest, silent }) => (
            <Row
              key={name}
              name={t(`system.source.${name}`)}
              note={newest ? formatDateTime(newest, locale) : undefined}
              status={!on ? "info" : silent ? "fail" : newest ? "ok" : "wait"}
              text={t(
                !on
                  ? "system.notSetUp"
                  : silent
                    ? "system.silent"
                    : newest
                      ? "system.current"
                      : "system.waiting",
              )}
            />
          ))}
        </Rows>
      </div>
      <Rows title={t("system.organizations")}>
        {data.organizations.map((row) => {
          const trouble = row.failed_jobs + row.late_jobs + row.silent_connections;
          return (
            <Row
              key={row.id}
              name={row.name}
              note={t("system.counts", {
                failed: row.failed_jobs,
                late: row.late_jobs,
                silent: row.silent_connections,
              })}
              status={!row.active ? "info" : trouble > 0 ? "wait" : "ok"}
              text={t(!row.active ? "users.inactive" : trouble > 0 ? "system.look" : "system.fine")}
            />
          );
        })}
      </Rows>
    </>
  );
}

export function SystemState() {
  const query = useSystem();
  return (
    <div className="space-y-4">
      {query.data ? (
        <Content data={query.data} />
      ) : (
        <Card>
          {query.isError ? (
            <ErrorState onRetry={() => void query.refetch()} />
          ) : (
            <SkeletonRows rows={8} />
          )}
        </Card>
      )}
      <BackupCard />
    </div>
  );
}
