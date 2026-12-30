// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { History, ListChecks, Pencil, Play, ScrollText } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import {
  type Job,
  type JobRun,
  type RunState,
  useJobs,
  useRunJob,
  useRunLog,
  useRuns,
  useSaveJob,
} from "@/api/jobs";
import { IconButton } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { Drawer } from "@/components/Drawer";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { explain, explainError, RecordForm } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { type Status, StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { en, type MessageKey } from "@/i18n/en";
import { addDays, marketToday } from "@/lib/day";
import { formatDate, formatDateTime } from "@/lib/format";
import { type Translate, usePreferences } from "@/preferences";
import { Card, Page } from "@/shell/Page";

const STATE: Record<RunState, { status: Status; label: MessageKey }> = {
  queued: { status: "wait", label: "jobs.queued" },
  running: { status: "info", label: "jobs.running" },
  ok: { status: "ok", label: "status.done" },
  failed: { status: "fail", label: "status.failed" },
};

/** Text for a name the server sends; the name itself when there is none. */
const named = (prefix: string, name: string, t: Translate) =>
  `${prefix}.${name}` in en ? t(`${prefix}.${name}` as MessageKey) : name;

function describe(run: JobRun, t: Translate): string {
  const counts = Object.entries(run.summary).map(
    ([name, value]) => `${named("count", name, t)}: ${value}`,
  );
  const problem = run.error ? [explain({ field: null, code: run.error }, t)] : [];
  return [...problem, ...counts].join(" · ");
}

function RunBadge({ run }: { run: JobRun }) {
  const { t } = usePreferences();
  const { status, label } = STATE[run.state];
  return <StatusBadge status={status}>{t(label)}</StatusBadge>;
}

type Panel = { type: "edit" | "backfill"; job: Job } | { type: "log"; run: JobRun };

function JobTable({ jobs, onOpen }: { jobs: Job[]; onOpen: (panel: Panel) => void }) {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const run = useRunJob();
  const operator = useMe().data?.role !== "viewer";

  const runNow = (job: Job) =>
    run.mutate({ id: job.id }, { onError: (error) => toast("fail", explainError(error, t)) });

  const columns: ColumnDef<Job, unknown>[] = [
    {
      id: "job",
      header: t("jobs.job"),
      accessorFn: (job) => named("job", job.kind, t),
      cell: ({ getValue }) => <span className="font-medium">{String(getValue())}</span>,
    },
    { id: "schedule", header: t("jobs.schedule"), accessorKey: "schedule" },
    {
      id: "next",
      header: t("jobs.next"),
      accessorKey: "next_run_at",
      cell: ({ row }) =>
        row.original.next_run_at ? formatDateTime(row.original.next_run_at, locale) : t("conn.off"),
    },
    {
      id: "last",
      header: t("jobs.last"),
      accessorFn: (job) => job.last_run?.finished_at,
      cell: ({ row: { original: job } }) =>
        job.last_run ? (
          <span className="flex items-center gap-2">
            <RunBadge run={job.last_run} />
            <span className="text-muted">
              {job.last_run.finished_at && formatDateTime(job.last_run.finished_at, locale)}
            </span>
          </span>
        ) : (
          "–"
        ),
    },
  ];
  if (operator) {
    columns.push({
      id: "actions",
      header: t("jobs.actions"),
      meta: { action: true },
      cell: ({ row: { original: job } }) => (
        <span className="-my-1.5 flex justify-end">
          <IconButton
            icon={Play}
            label={t("jobs.runNow")}
            disabled={run.isPending}
            onClick={() => runNow(job)}
          />
          {job.kind !== "session-cleanup" && (
            <IconButton
              icon={History}
              label={t("jobs.backfill")}
              onClick={() => onOpen({ type: "backfill", job })}
            />
          )}
          <IconButton
            icon={Pencil}
            label={t("form.edit")}
            onClick={() => onOpen({ type: "edit", job })}
          />
        </span>
      ),
    });
  }
  return (
    <DataTable
      name="jobs"
      toolbar={false}
      rows={jobs}
      columns={columns}
      rowId={(job) => String(job.id)}
      empty={
        <EmptyState icon={ListChecks} title={t("page.jobs.empty")} text={t("page.jobs.hint")} />
      }
    />
  );
}

function RunTable({ onOpen }: { onOpen: (panel: Panel) => void }) {
  const { t, locale } = usePreferences();
  const runs = useRuns();
  if (runs.isPending) return <SkeletonRows />;
  if (runs.isError) return <ErrorState onRetry={() => void runs.refetch()} />;
  const columns: ColumnDef<JobRun, unknown>[] = [
    {
      id: "started",
      header: t("jobs.started"),
      accessorKey: "started_at",
      cell: ({ row }) =>
        row.original.started_at ? formatDateTime(row.original.started_at, locale) : "–",
    },
    { id: "job", header: t("jobs.job"), accessorFn: (run) => named("job", run.kind, t) },
    {
      id: "day",
      header: t("jobs.day"),
      accessorKey: "target_day",
      cell: ({ row }) => formatDate(row.original.target_day, locale),
    },
    {
      id: "origin",
      header: t("jobs.origin"),
      accessorFn: (run) =>
        t(run.backfill ? "jobs.backfill" : run.planned_for ? "jobs.planned" : "jobs.byHand"),
    },
    {
      id: "state",
      header: t("users.state"),
      accessorFn: (run) => t(STATE[run.state].label),
      cell: ({ row }) => <RunBadge run={row.original} />,
    },
    { id: "result", header: t("jobs.result"), accessorFn: (run) => describe(run, t) },
    {
      id: "log",
      header: t("jobs.log"),
      meta: { action: true },
      cell: ({ row }) => (
        <IconButton
          icon={ScrollText}
          label={t("jobs.log")}
          className="-my-1.5"
          onClick={() => onOpen({ type: "log", run: row.original })}
        />
      ),
    },
  ];
  return (
    <DataTable
      name="runs"
      rows={runs.data}
      columns={columns}
      rowId={(run) => String(run.id)}
      empty={<EmptyState icon={History} title={t("jobs.noRuns")} text={t("page.jobs.hint")} />}
    />
  );
}

function RunLog({ run }: { run: JobRun }) {
  const { t } = usePreferences();
  const log = useRunLog(run);
  if (log.isPending) return <SkeletonRows />;
  if (log.isError) return <ErrorState onRetry={() => void log.refetch()} />;
  return (
    <div className="space-y-3 p-4">
      <div className="flex items-center gap-2">
        <RunBadge run={run} />
        {describe(run, t)}
      </div>
      <pre className="overflow-x-auto rounded border border-line bg-canvas p-3 text-xs">
        {log.data.log || t("jobs.noLog")}
      </pre>
    </div>
  );
}

function PanelContent({ panel, onClose }: { panel: Panel; onClose: () => void }) {
  const { t } = usePreferences();
  const toast = useToast();
  const save = useSaveJob();
  const run = useRunJob();
  if (panel.type === "log") return <RunLog run={panel.run} />;
  const { job } = panel;
  if (panel.type === "edit") {
    return (
      <RecordForm
        fields={[
          {
            name: "schedule",
            label: t("jobs.schedule"),
            type: "text",
            required: true,
            hint: t("jobs.scheduleHint"),
          },
          { name: "enabled", label: t("conn.enabled"), type: "check" },
        ]}
        initial={{ ...job }}
        pending={save.isPending}
        error={save.error}
        onCancel={onClose}
        onSubmit={(values) =>
          save.mutate(
            { id: job.id, schedule: String(values.schedule ?? ""), enabled: !!values.enabled },
            { onSuccess: onClose },
          )
        }
      />
    );
  }
  const yesterday = addDays(marketToday(), -1);
  return (
    <RecordForm
      fields={[
        { name: "first", label: t("md.from"), type: "date", required: true },
        { name: "last", label: t("md.to"), type: "date", required: true, hint: t("jobs.backfillHint") },
      ]}
      initial={{ first: addDays(yesterday, -6), last: yesterday }}
      submitLabel={t("jobs.start")}
      pending={run.isPending}
      error={run.error}
      onCancel={onClose}
      onSubmit={(values) =>
        run.mutate(
          { id: job.id, days: values as { first: string; last: string } },
          {
            onSuccess: (runs) => {
              toast("ok", t("jobs.queuedCount", { count: runs.length }));
              onClose();
            },
          },
        )
      }
    />
  );
}

export function JobsPage() {
  const { t } = usePreferences();
  const jobs = useJobs();
  const [panel, setPanel] = useState<Panel | null>(null);
  const close = () => setPanel(null);
  const title =
    panel &&
    (panel.type === "log"
      ? `${named("job", panel.run.kind, t)} · ${t("jobs.log")}`
      : `${named("job", panel.job.kind, t)} · ${t(panel.type === "edit" ? "form.edit" : "jobs.backfill")}`);

  let table = <SkeletonRows rows={3} />;
  if (jobs.isError) table = <ErrorState onRetry={() => void jobs.refetch()} />;
  else if (jobs.data) table = <JobTable jobs={jobs.data} onOpen={setPanel} />;
  return (
    <Page title={t("nav.jobs")}>
      <Card>{table}</Card>
      <Card>
        <h2 className="border-b border-line px-4 py-4 text-base font-semibold">{t("jobs.runs")}</h2>
        <RunTable onOpen={setPanel} />
      </Card>
      {panel && (
        <Drawer
          title={title ?? ""}
          onClose={close}
          width={panel.type === "log" ? "wide" : "normal"}
        >
          <PanelContent panel={panel} onClose={close} />
        </Drawer>
      )}
    </Page>
  );
}
