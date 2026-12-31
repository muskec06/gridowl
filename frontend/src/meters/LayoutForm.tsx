// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { type FormEvent, type ReactNode, useId, useState } from "react";
import {
  type Layout,
  type LayoutRest,
  type Role,
  ROLES,
  useLayoutTrial,
  useSaveLayout,
  useWorkbook,
  type Workbook,
} from "@/api/imports";
import { Button } from "@/components/Button";
import { ErrorState } from "@/components/ErrorState";
import { Field, INPUT_CLASS } from "@/components/Field";
import { explainError } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
import { usePreferences } from "@/preferences";
import { FileTable } from "./FileTable";

type Draft = Workbook["draft"] & { zero_missing: boolean };

/** The layout, or null while something it needs is missing. */
export function toLayout(draft: Draft, rows: string[][], sheets: number): Layout | null {
  const header = rows[draft.header_row - 1] ?? [];
  const column = (role: Role) => {
    const index = draft[role];
    const name = index === null ? "" : (header[index] ?? "").trim();
    return index === null || !name ? null : { index, name };
  };
  const found = Object.fromEntries(ROLES.map((role) => [role, column(role)])) as Pick<Layout, Role>;
  if (!found.time || (!found.consumption && !found.generation)) return null;
  if (draft.clock === "number" && !found.date) return null;
  if (ROLES.some((role) => draft[role] !== null && !found[role])) return null; // no heading there
  return {
    ...draft,
    ...found,
    // the only sheet may have another name next month
    sheet: sheets > 1 ? draft.sheet : null,
    meter_from: found.meter ? "column" : draft.meter_from === "column" ? "choice" : draft.meter_from,
  };
}

interface ChoiceProps<T extends string | number> {
  label: string;
  value: T;
  options: [T, string][];
  onChange: (value: T) => void;
}

function Choice<T extends string | number>({ label, value, options, onChange }: ChoiceProps<T>) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-xs font-medium text-muted">
        {label}
      </label>
      <select
        id={id}
        className={INPUT_CLASS}
        value={value}
        onChange={(event) =>
          onChange(options.find(([key]) => String(key) === event.target.value)![0])
        }
      >
        {options.map(([key, text]) => (
          <option key={key} value={key}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}

interface SheetProps {
  rows: string[][];
  draft: Draft;
  onChange: (change: Partial<Draft>) => void;
}

/** The first rows of the sheet: which row has the headings, and what each column is. */
function Sheet({ rows, draft, onChange }: SheetProps) {
  const { t } = usePreferences();
  const width = Math.max(0, ...rows.map((row) => row.length));
  const indexes = Array.from({ length: width }, (_, index) => index);
  const roleOf = (index: number) => ROLES.find((role) => draft[role] === index) ?? "";
  const assign = (index: number, role: string) => {
    const change: Partial<Draft> = {};
    const before = roleOf(index);
    if (before) change[before] = null;
    if (role) change[role as Role] = index;
    onChange(change);
  };
  return (
    <div className="overflow-x-auto rounded border border-line">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-line">
            <th className="px-2 py-2 text-left font-medium text-muted">{t("layout.heading")}</th>
            {indexes.map((index) => (
              <th key={index} className="px-1 py-2">
                <select
                  aria-label={t("layout.column", { column: index + 1 })}
                  className={`h-8 min-w-28 rounded border px-1 font-medium max-md:h-thumb ${roleOf(index) ? "border-accent bg-accent/[0.12]" : "border-line bg-canvas text-muted"}`}
                  value={roleOf(index)}
                  onChange={(event) => assign(index, event.target.value)}
                >
                  <option value="">{t("layout.unused")}</option>
                  {ROLES.map((role) => (
                    <option key={role} value={role}>
                      {t(`layout.role.${role}`)}
                    </option>
                  ))}
                </select>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, number) => (
            <tr
              // the rows of a file never change their order
              key={number} // oxlint-disable-line react/no-array-index-key
              className={`border-b border-line last:border-0 ${number + 1 === draft.header_row ? "bg-raised font-medium" : ""}`}
            >
              <td className="px-2 py-1">
                <input
                  type="radio"
                  name="header-row"
                  className="accent-accent"
                  aria-label={t("layout.headingRow", { row: number + 1 })}
                  checked={number + 1 === draft.header_row}
                  onChange={() => onChange({ header_row: number + 1 })}
                />
              </td>
              {indexes.map((index) => (
                <td key={index} className="max-w-48 truncate whitespace-nowrap px-2 py-1">
                  {row[index]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

interface FormProps {
  file: File;
  onDone: (saved: boolean) => void;
}

function Describe({ file, workbook, onDone }: FormProps & { workbook: Workbook }) {
  const { t } = usePreferences();
  const toast = useToast();
  const names = Object.keys(workbook.sheets);
  const [draft, setDraft] = useState<Draft>({
    ...workbook.draft,
    sheet: workbook.draft.sheet ?? names[0] ?? null,
    zero_missing: false,
  });
  const change = (values: Partial<Draft>) => setDraft((now) => ({ ...now, ...values }));
  const rows = workbook.sheets[draft.sheet ?? ""] ?? [];
  const layout = toLayout(draft, rows, names.length);
  const trial = useLayoutTrial(file, layout);
  const save = useSaveLayout();
  // everything but the meter must be right before the layout is kept
  const readable =
    layout !== null &&
    !trial.isPlaceholderData &&
    (trial.data?.files.some(
      ({ problem }) => !problem || problem === "choose_meter" || problem === "unknown_meter",
    ) ??
      false);
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get("name")).trim();
    if (!layout || !name) return;
    save.mutate(
      { name, spec: layout },
      {
        onSuccess: () => {
          toast("ok", t("layout.saved"));
          onDone(true);
        },
      },
    );
  };
  let outcome: ReactNode;
  if (!layout) outcome = <p className="text-wait">{t("layout.needs")}</p>;
  else if (trial.isError) outcome = <ErrorState onRetry={() => void trial.refetch()} />;
  else if (!trial.data) outcome = <SkeletonRows rows={1} />;
  else {
    outcome = (
      <div className={`rounded border border-line ${trial.isPlaceholderData ? "opacity-60" : ""}`}>
        <FileTable files={trial.data.files} />
      </div>
    );
  }
  const rest = <K extends keyof LayoutRest>(key: K) => (value: LayoutRest[K]) =>
    change({ [key]: value });
  return (
    <form onSubmit={submit} className="flex min-h-full flex-col">
      <div className="flex-1 space-y-4 p-4">
        <p className="text-muted">{t("layout.hint")}</p>
        {names.length > 1 && (
          <Choice
            label={t("layout.sheet")}
            value={draft.sheet ?? ""}
            options={names.map((name) => [name, name])}
            onChange={(sheet) => change({ sheet })}
          />
        )}
        <Sheet rows={rows} draft={draft} onChange={change} />
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <Choice
            label={t("layout.minutes")}
            value={draft.minutes}
            options={[
              [60, t("layout.hourly")],
              [15, t("layout.quarterly")],
            ]}
            onChange={rest("minutes")}
          />
          <Choice
            label={t("layout.clock")}
            value={draft.clock}
            options={[
              ["start", t("layout.clock.start")],
              ["end", t("layout.clock.end")],
              ["number", t("layout.clock.number")],
            ]}
            onChange={rest("clock")}
          />
          <Choice
            label={t("layout.unit")}
            value={draft.unit}
            options={[
              ["kWh", "kWh"],
              ["MWh", "MWh"],
            ]}
            onChange={rest("unit")}
          />
          {draft.meter === null && (
            <Choice
              label={t("md.meter")}
              value={draft.meter_from === "file_name" ? "file_name" : "choice"}
              options={[
                ["choice", t("layout.from.choice")],
                ["file_name", t("layout.from.file_name")],
              ]}
              onChange={rest("meter_from")}
            />
          )}
        </div>
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            className="accent-accent"
            checked={draft.zero_missing}
            onChange={(event) => change({ zero_missing: event.target.checked })}
          />
          {t("layout.zero")}
        </label>
        <div className="space-y-2">
          <h3 className="font-medium">{t("layout.outcome")}</h3>
          {outcome}
        </div>
        <Field label={t("layout.name")} name="name" maxLength={100} required />
        {save.isError && (
          <p role="alert" className="text-fail">
            {explainError(save.error, t)}
          </p>
        )}
      </div>
      <div className="sticky bottom-0 flex justify-end gap-2 border-t border-line bg-surface p-4">
        <Button onClick={() => onDone(false)}>{t("form.cancel")}</Button>
        <Button type="submit" variant="primary" disabled={!readable || save.isPending}>
          {t("layout.save")}
        </Button>
      </div>
    </form>
  );
}

/** A person says once how the workbooks of a portal are written. */
export function LayoutForm({ file, onDone }: FormProps) {
  const workbook = useWorkbook(file);
  if (workbook.isPending) return <SkeletonRows />;
  if (workbook.isError) return <ErrorState onRetry={() => void workbook.refetch()} />;
  return <Describe file={file} workbook={workbook.data} onDone={onDone} />;
}
