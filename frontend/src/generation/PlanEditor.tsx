// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Check, Download, Save } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import {
  type Plan,
  type PlanIssue,
  useApprovePlan,
  useChangePlan,
  useExportPlan,
} from "@/api/generation";
import type { Plant } from "@/api/masterData";
import { Button } from "@/components/Button";
import { INPUT_CLASS } from "@/components/Field";
import { HourGrid, TENTHS } from "@/components/HourGrid";
import { explainError } from "@/components/RecordForm";
import { StatusBadge } from "@/components/StatusBadge";
import { TimeSeriesChart } from "@/components/TimeSeriesChart";
import { useToast } from "@/components/Toast";
import { formatDateTime } from "@/lib/format";
import { unsavedOf, useKeepUnsaved } from "@/lib/unsaved";
import { STATE } from "@/offers/OfferEditor";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

interface Edits {
  mw: string[];
  note: string;
}

function Issues({ issues }: { issues: PlanIssue[] }) {
  const { t } = usePreferences();
  return (
    <ul className="space-y-2 p-4">
      {issues.length === 0 && (
        <li>
          <StatusBadge status="ok">{t("offer.noIssues")}</StatusBadge>
        </li>
      )}
      {issues.map(({ code, blocking, periods }) => (
        <li key={code} className="flex items-start gap-2">
          <StatusBadge status={blocking ? "fail" : "wait"}>
            {t(blocking ? "offer.error" : "offer.warning")}
          </StatusBadge>
          <span>
            {t(`plan.issue.${code}`)}
            {periods.length > 0 && (
              <span className="text-muted">
                {" "}
                {t("offer.hours", {
                  hours: periods.map((n) => String(n - 1).padStart(2, "0")).join(", "),
                })}
              </span>
            )}
          </span>
        </li>
      ))}
    </ul>
  );
}

function PlanFiles({ plan, plant }: { plan: Plan; plant: Plant }) {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const make = useExportPlan();
  const canMake = useMe().data?.role !== "viewer" && plan.state === "approved";
  const blocked = plan.issues.some((issue) => issue.blocking);
  return (
    <Card>
      <h2 className="border-b border-line px-4 py-3 text-base font-semibold">{t("offer.files")}</h2>
      <div className="space-y-3 p-4">
        {!plant.schedule_notification && <p className="text-muted">{t("error.no_schedule")}</p>}
        {canMake && plant.schedule_notification && (
          <>
            <Button
              icon={Download}
              disabled={make.isPending || blocked}
              onClick={() =>
                make.mutate(plan.id, {
                  onError: (error) => toast("fail", explainError(error, t)),
                })
              }
            >
              {t("offer.file.schedule")}
            </Button>
            <p className="text-wait">{t("offer.filesAssumed")}</p>
          </>
        )}
        {plan.exports.length === 0 ? (
          <p className="text-muted">{t("offer.noFiles")}</p>
        ) : (
          <ul className="space-y-1">
            {plan.exports.map((made) => (
              <li key={made.at + made.file} title={`SHA-256 ${made.sha256}`}>
                <span className="break-all">{made.file}</span>{" "}
                <span className="text-muted">
                  {`${made.by ?? "–"}, ${formatDateTime(made.at, locale)}`}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}

interface PlanEditorProps {
  plan: Plan;
  plant: Plant;
  /** MW per hour by which instructions move the plan. */
  change?: number[];
}

/** One version of a plan. A draft can be edited; the caller gives a key per version, so typed
 * values survive a refresh and are dropped with the version. */
export function PlanEditor({ plan, plant, change: told }: PlanEditorProps) {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const change = useChangePlan();
  const approve = useApprovePlan();
  const canEdit = useMe().data?.role !== "viewer" && plan.state === "draft";
  const draft = `plan-${plan.id}`;
  const before = canEdit ? unsavedOf<Edits>(draft) : undefined;
  const stored = plan.hours.map((hour) =>
    hour.mw.toFixed(1).replace(".", locale === "tr" ? "," : "."),
  );
  const [typed, setMw] = useState(before?.mw ?? stored);
  const mw = canEdit ? typed : stored;
  const [note, setNote] = useState(before?.note ?? plan.note ?? "");

  const values = mw.map((text) => (TENTHS.accept(text) ? TENTHS.read(text) : null));
  const changed = values.map((value, i) => value !== plan.hours[i]!.mw);
  const dirty = changed.includes(true) || note.trim() !== (plan.note ?? "");
  useKeepUnsaved<Edits>(draft, { mw, note }, canEdit && dirty);
  const over = plan.hours.map((hour, i) => (values[i] ?? 0) > hour.available_mw + 1e-6);
  const blocked = plan.issues.some((issue) => issue.blocking);
  const busy = change.isPending || approve.isPending;
  const failed = (error: Error) => toast("fail", explainError(error, t));

  const save = () =>
    change.mutate(
      { id: plan.id, mw: values.map(Number), note: note.trim() || null },
      { onSuccess: () => toast("ok", t("form.saved")), onError: failed },
    );
  // what is typed is judged at once; the server says the same when it is stored
  const above = over.flatMap((bad, i) => (bad ? [i + 1] : []));
  const issues: PlanIssue[] = [
    ...plan.issues.filter((issue) => issue.code !== "above_available"),
    ...(above.length ? [{ code: "above_available", blocking: true, periods: above } as const] : []),
  ];
  const marked = new Map(above.map((period) => [period, t("plan.issue.above_available")]));
  return (
    <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <Card>
        <div className="flex min-h-14 flex-wrap items-center gap-3 border-b border-line px-4 py-2">
          <h2 className="text-base font-semibold">{t("offer.version", { version: plan.version })}</h2>
          <StatusBadge status={STATE[plan.state]}>{t(`offer.${plan.state}`)}</StatusBadge>
          <span className="flex-1" />
          {canEdit && (
            <>
              <Button
                icon={Save}
                disabled={!dirty || values.includes(null) || over.includes(true) || busy}
                onClick={save}
              >
                {t("form.save")}
              </Button>
              <Button
                variant="primary"
                icon={Check}
                disabled={dirty || blocked || busy}
                title={dirty ? t("offer.saveFirst") : undefined}
                onClick={() =>
                  approve.mutate(plan.id, {
                    onSuccess: () => toast("ok", t("plan.approvedNow")),
                    onError: failed,
                  })
                }
              >
                {t("offer.approve")}
              </Button>
            </>
          )}
        </div>
        <div className="border-b border-line px-4 py-3">
          <label className="text-xs text-muted">
            {t("offer.note")}
            <input
              className={`${INPUT_CLASS} mt-1 text-ink`}
              disabled={!canEdit}
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
          </label>
        </div>
        <HourGrid
          caption={t("offer.version", { version: plan.version })}
          header={t("plan.mw")}
          values={mw}
          format={TENTHS}
          onChange={canEdit ? setMw : undefined}
          onBadPaste={() => toast("fail", t("plan.badPaste"))}
          changed={changed}
          marked={marked}
          columns={[
            {
              id: "available",
              header: t("outage.available"),
              values: plan.hours.map((hour) => hour.available_mw),
              digits: 2,
              total: false,
            },
            ...(told
              ? [{ id: "told", header: t("instruction.change"), values: told, digits: 2 }]
              : []),
          ]}
        />
      </Card>
      <div className="flex min-w-0 flex-col gap-4">
        {plan.state !== "cancelled" && (
          <Card>
            <h2 className="border-b border-line px-4 py-3 text-base font-semibold">
              {t("offer.checks")}
            </h2>
            <Issues issues={issues} />
          </Card>
        )}
        {plan.state !== "draft" && <PlanFiles plan={plan} plant={plant} />}
        <Card>
          <TimeSeriesChart
            label={t("plan.plan")}
            provisionalLabel=""
            unit="MW"
            step="hour"
            digits={1}
            stepped
            limit={{
              label: t("outage.availablePower"),
              values: plan.hours.map((hour) => hour.available_mw),
            }}
            comparison={
              told && {
                label: t("instruction.with"),
                values: told.map((more, i) => (values[i] ?? 0) + more),
              }
            }
            points={plan.hours.map((hour, i) => ({
              start: hour.hour,
              value: values[i] ?? null,
              provisional: false,
            }))}
          />
        </Card>
      </div>
    </div>
  );
}
