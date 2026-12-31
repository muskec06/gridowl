// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { type FormEvent, type ReactNode, useId } from "react";
import { ApiError, type FieldProblem } from "@/api/client";
import { en, type MessageKey } from "@/i18n/en";
import { type Translate, usePreferences } from "@/preferences";
import { fromClock, toClock } from "@/lib/day";
import { parseClock } from "@/lib/dayText";
import { Button } from "./Button";
import { CLOCK_PATTERN, FormDate } from "./DateField";
import { INPUT_CLASS } from "./Field";

export interface FormField {
  name: string;
  label: string;
  type: "text" | "number" | "date" | "select" | "check" | "password" | "time" | "datetime";
  required?: boolean;
  hint?: string;
  options?: { value: string | number; label: string }[];
}

type Values = Record<string, unknown>;

/** Form controls give strings; the API wants numbers, booleans and null. */
export function readForm(form: HTMLFormElement, fields: FormField[]): Values {
  const data = new FormData(form);
  return Object.fromEntries(
    fields.map(({ name, type, options }) => {
      const raw = String(data.get(name) ?? "").trim();
      if (type === "check") return [name, data.has(name)];
      if (raw === "") return [name, null];
      if (type === "datetime") return [name, fromClock(raw)];
      if (type === "time") return [name, parseClock(raw)];
      const numeric = type === "number" || typeof options?.[0]?.value === "number";
      return [name, numeric ? Number(raw) : raw];
    }),
  );
}

/** One sentence for an error of any request. */
export function explainError(error: Error, t: Translate): string {
  const problem = error instanceof ApiError ? error.problems[0] : undefined;
  return problem ? explain(problem, t) : t("state.errorText");
}

export function explain(problem: FieldProblem, t: Translate): string {
  const key = `error.${problem.code}`;
  return t(key in en ? (key as MessageKey) : "error.invalid");
}

function startValue({ type }: FormField, value: unknown): string {
  if (value == null) return "";
  return type === "datetime" ? toClock(String(value)) : String(value);
}

interface RecordFormProps {
  fields: FormField[];
  initial: Values;
  submitLabel?: string;
  pending: boolean;
  error: Error | null;
  onSubmit: (values: Values) => void;
  onCancel: () => void;
}

/** Form built from a field list; the server's answer is shown next to the field it is about. */
export function RecordForm(props: RecordFormProps) {
  const { fields, initial, pending, error, onSubmit, onCancel } = props;
  const { t } = usePreferences();
  const id = useId();
  const problems = error instanceof ApiError ? error.problems : [];
  const general = problems.filter((p) => !fields.some((f) => f.name === p.field));

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSubmit(readForm(event.currentTarget, fields));
  };

  return (
    <form onSubmit={submit} className="flex min-h-full flex-col">
      <div className="flex-1 space-y-4 p-4">
        {fields.map((field) => {
          const problem = problems.find((p) => p.field === field.name);
          const inputId = `${id}-${field.name}`;
          const shared = {
            id: inputId,
            name: field.name,
            required: field.required,
            "aria-invalid": problem ? true : undefined,
            "aria-describedby": problem || field.hint ? `${inputId}-note` : undefined,
          };
          const value = initial[field.name];
          let control: ReactNode;
          if (field.type === "check") {
            return (
              <label key={field.name} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  className="accent-accent"
                  defaultChecked={Boolean(value)}
                  {...shared}
                  required={false}
                />
                {field.label}
                {field.hint && (
                  <span id={`${inputId}-note`} className="text-xs text-muted">
                    {field.hint}
                  </span>
                )}
              </label>
            );
          } else if (field.type === "select") {
            control = (
              <select className={INPUT_CLASS} defaultValue={String(value ?? "")} {...shared}>
                <option value="">{t("form.none")}</option>
                {field.options?.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            );
          } else if (field.type === "date" || field.type === "datetime") {
            control = (
              <FormDate
                {...shared}
                clock={field.type === "datetime"}
                initial={startValue(field, value)}
              />
            );
          } else {
            const time = field.type === "time";
            control = (
              <input
                type={time ? "text" : field.type}
                inputMode={time ? "numeric" : undefined}
                pattern={time ? CLOCK_PATTERN : undefined}
                title={time ? t("day.clockFormat") : undefined}
                autoComplete={field.type === "password" ? "new-password" : undefined}
                step={field.type === "number" ? "any" : undefined}
                className={INPUT_CLASS}
                defaultValue={startValue(field, value)}
                {...shared}
              />
            );
          }
          return (
            <div key={field.name}>
              <label htmlFor={inputId} className="mb-1 block text-xs font-medium text-muted">
                {field.label}
                {field.required && <span aria-hidden> *</span>}
              </label>
              {control}
              {(problem || field.hint) && (
                <p
                  id={`${inputId}-note`}
                  className={`mt-1 text-xs ${problem ? "text-fail" : "text-muted"}`}
                >
                  {problem ? explain(problem, t) : field.hint}
                </p>
              )}
            </div>
          );
        })}
        {error && (general.length > 0 || problems.length === 0) && (
          <p role="alert" className="text-fail">
            {general[0] ? explain(general[0], t) : t("state.errorText")}
          </p>
        )}
      </div>
      <div className="sticky bottom-0 flex justify-end gap-2 border-t border-line bg-surface p-4">
        <Button onClick={onCancel}>{t("form.cancel")}</Button>
        <Button type="submit" variant="primary" disabled={pending}>
          {props.submitLabel ?? t("form.save")}
        </Button>
      </div>
    </form>
  );
}
