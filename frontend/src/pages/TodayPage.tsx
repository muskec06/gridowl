// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { AlarmClock, CircleCheck, CircleDashed, Layers } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Link } from "react-router";
import { FirstSteps } from "@/account/FirstSteps";
import { useMe } from "@/api/auth";
import { useAccuracy } from "@/api/forecast";
import { useJobs } from "@/api/jobs";
import {
  type Deadlines,
  type LoopStep,
  type StepName,
  type UnitDay,
  useDaySteps,
  useDeadlines,
  useSaveDeadlines,
} from "@/api/offers";
import { useMeterStatus } from "@/api/readings";
import { Button } from "@/components/Button";
import { DeadlineChip } from "@/components/DeadlineChip";
import { Drawer } from "@/components/Drawer";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { RecordForm } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { StatCard } from "@/components/StatCard";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { YesterdayCards } from "@/imbalance/YesterdayCard";
import { addDays, marketToday, useDeliveryDay } from "@/lib/day";
import { formatDateTime, formatDay, formatNumber } from "@/lib/format";
import { LateMeters } from "@/meters/LateMeters";
import { usePreferences } from "@/preferences";
import { Card, Page } from "@/shell/Page";

const STEPS: (keyof Deadlines)[] = ["readings", "forecast", "prepared", "approved", "exported", "scheduled"];

function DeadlinesForm({ initial, onClose }: { initial: Deadlines; onClose: () => void }) {
  const { t } = usePreferences();
  const toast = useToast();
  const save = useSaveDeadlines();
  return (
    <RecordForm
      fields={STEPS.map((step, i) => ({
        name: step,
        label: t(`today.step.${step}`),
        type: "time" as const,
        required: true,
        hint: i === 0 ? t("today.deadlinesHint") : undefined,
      }))}
      initial={initial}
      pending={save.isPending}
      error={save.error}
      onCancel={onClose}
      onSubmit={(values) =>
        save.mutate(values as Deadlines, {
          onSuccess: () => {
            toast("ok", t("form.saved"));
            onClose();
          },
        })
      }
    />
  );
}

function DeadlinesButton() {
  const { t } = usePreferences();
  const [open, setOpen] = useState(false);
  const deadlines = useDeadlines().data;
  return (
    <>
      <Button icon={AlarmClock} disabled={!deadlines} onClick={() => setOpen(true)}>
        {t("today.deadlines")}
      </Button>
      {open && deadlines && (
        <Drawer title={t("today.deadlines")} onClose={() => setOpen(false)}>
          <DeadlinesForm initial={deadlines} onClose={() => setOpen(false)} />
        </Drawer>
      )}
    </>
  );
}

const PLACE: Record<StepName, string> = {
  readings: "/meters",
  forecast: "/forecast",
  prepared: "/offers",
  approved: "/offers",
  exported: "/offers",
  sent: "/offers",
  scheduled: "/offers",
  notified: "/offers",
};

function StepRow({ step, to, next }: { step: LoopStep; to: string; next: boolean }) {
  const { t, locale } = usePreferences();
  const Icon = step.done ? CircleCheck : CircleDashed;
  let note = "";
  if (step.lacking_hours > 0) note = t("today.lacking", { count: step.lacking_hours });
  if (step.simple) note = t("offer.issue.forecast_simple");
  return (
    <li
      aria-current={next ? "step" : undefined}
      className={`flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-l-2 border-b-line/60 px-4 py-3 last:border-b-0 ${
        next ? "border-l-accent bg-raised/50" : "border-l-transparent"
      }`}
    >
      <Icon size={18} aria-hidden className={step.done ? "text-ok" : "text-muted"} />
      <div className="min-w-0 flex-1">
        <Link to={to} className={`hover:underline ${next ? "font-semibold" : ""}`}>
          {t(`today.step.${step.step}`)}
        </Link>
        {note && <div className="text-xs text-wait">{note}</div>}
      </div>
      {step.done ? (
        <>
          {step.at && (
            <span className="text-xs tabular-nums text-muted">
              {formatDateTime(step.at, locale)}
            </span>
          )}
          <StatusBadge status="ok">{t("today.done")}</StatusBadge>
        </>
      ) : (
        <DeadlineChip due={step.due_at} />
      )}
    </li>
  );
}

function UnitSteps({ unit, day }: { unit: UnitDay; day: string }) {
  const { t } = usePreferences();
  const next = unit.steps.find((step) => !step.done);
  const done = unit.steps.filter((step) => step.done).length;
  return (
    <Card>
      <div className="flex items-center gap-3 border-b border-line px-4 py-3">
        <h2 className="flex-1 text-base font-semibold">{unit.name}</h2>
        <StatusBadge status={next ? "info" : "ok"}>
          {t("today.progress", { done, all: unit.steps.length })}
        </StatusBadge>
      </div>
      <ol>
        {unit.steps.map((step) => (
          <StepRow
            key={step.step}
            step={step}
            next={step === next}
            to={
              unit.plant_id === null
                ? `${PLACE[step.step]}?day=${day}&unit=${unit.settlement_unit_id}`
                : `/generation/${unit.plant_id}/plan?day=${day}`
            }
          />
        ))}
      </ol>
    </Card>
  );
}

function NoteLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link className="text-accent hover:underline" to={to}>
      {children}
    </Link>
  );
}

function Yesterday({ unit, named }: { unit: UnitDay; named: boolean }) {
  const { t, locale } = usePreferences();
  const query = useAccuracy(unit.settlement_unit_id, 1);
  const day = query.data?.days[0];
  const mape = day?.mape ?? null;
  let note: ReactNode = t("today.noError");
  if (query.isError) note = t("state.errorText");
  else if (mape !== null) {
    note = (
      <NoteLink to={`/forecast?day=${addDays(marketToday(), -1)}&unit=${unit.settlement_unit_id}`}>
        {t("today.seeForecast")}
      </NoteLink>
    );
  }
  return (
    <StatCard
      label={named ? `${t("today.error")} · ${unit.name}` : t("today.error")}
      loading={query.isPending}
      value={formatNumber(mape, locale, 1)}
      unit={mape === null ? undefined : "%"}
      note={note}
    />
  );
}

function Counts() {
  const { t } = usePreferences();
  const meters = useMeterStatus();
  const jobs = useJobs();
  const failed = jobs.data?.filter((job) => job.last_run?.state === "failed") ?? [];
  return (
    <>
      <StatCard
        label={t("today.late")}
        loading={meters.isPending}
        value={meters.data ? String(meters.data.filter((row) => row.late).length) : "–"}
        note={
          meters.isError ? t("state.errorText") : <NoteLink to="/meters">{t("nav.meters")}</NoteLink>
        }
      />
      <StatCard
        label={t("today.failedJobs")}
        loading={jobs.isPending}
        value={jobs.data ? String(failed.length) : "–"}
        note={
          jobs.isError ? t("state.errorText") : <NoteLink to="/jobs">{t("nav.jobs")}</NoteLink>
        }
      />
    </>
  );
}

export function TodayPage() {
  const { t, locale } = usePreferences();
  const [day] = useDeliveryDay();
  const query = useDaySteps(day);
  const canEdit = useMe().data?.role !== "viewer";

  const suppliers = query.data?.filter((unit) => unit.plant_id === null) ?? [];

  let content = (
    <Card>
      <SkeletonRows rows={5} />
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
        <EmptyState icon={Layers} title={t("forecast.noUnit")} text={t("forecast.noUnitHint")} />
      </Card>
    );
  } else if (query.data) {
    content = (
      <div className="grid items-start gap-4 xl:grid-cols-2">
        {query.data.map((unit) => (
          <UnitSteps key={unit.settlement_unit_id} unit={unit} day={day} />
        ))}
      </div>
    );
  }
  return (
    <Page
      title={t("nav.today")}
      subtitle={t("today.subtitle", { day: formatDay(day, locale) })}
      actions={canEdit && <DeadlinesButton />}
    >
      <FirstSteps />
      {content}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {suppliers.map((unit) => (
          <Yesterday key={unit.settlement_unit_id} unit={unit} named={suppliers.length > 1} />
        ))}
        <YesterdayCards />
        <Counts />
      </div>
      <LateMeters />
    </Page>
  );
}
