// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import type { FileReport } from "@/api/imports";
import { useCollection } from "@/api/masterData";
import { Button } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { INPUT_CLASS } from "@/components/Field";
import { explain } from "@/components/RecordForm";
import { StatusBadge } from "@/components/StatusBadge";
import { formatDate, formatMonth, formatNumber } from "@/lib/format";
import { type Locale, usePreferences } from "@/preferences";

const count = (id: "new" | "changed" | "not_arrived" | "incomplete", label: string) => ({
  id,
  header: label,
  accessorKey: id,
  meta: { numeric: true },
});

/** A whole month by its name, anything else by its days. */
export function spanText(first: string | null, last: string | null, locale: Locale) {
  if (!first || !last) return null;
  const [year, month] = first.split("-").map(Number) as [number, number];
  const end = new Date(Date.UTC(year, month, 0)).toISOString().slice(0, 10);
  if (first.endsWith("-01") && last === end) return formatMonth(year, month, locale);
  const from = formatDate(first, locale);
  return first === last ? from : `${from} – ${formatDate(last, locale)}`;
}

function MeterChoice({ file, onChoose }: { file: string; onChoose: (meter: number) => void }) {
  const { t } = usePreferences();
  const meters = useCollection("meters").data ?? [];
  return (
    <select
      aria-label={`${t("layout.whichMeter")} ${file}`}
      className={INPUT_CLASS}
      value=""
      onChange={(event) => onChoose(Number(event.target.value))}
    >
      <option value="">{t("layout.whichMeter")}</option>
      {meters.map((meter) => (
        <option key={meter.id} value={meter.id}>
          {meter.name}
        </option>
      ))}
    </select>
  );
}

interface FileTableProps {
  files: FileReport[];
  /** Describe the layout of a file nobody knows. */
  onDescribe?: (file: string) => void;
  onMeter?: (file: string, meter: number) => void;
}

export function FileTable({ files, onDescribe, onMeter }: FileTableProps) {
  const { t, locale } = usePreferences();
  const columns: ColumnDef<FileReport, unknown>[] = [
    {
      id: "meter",
      header: t("md.meter"),
      accessorFn: (file) => file.meter_name ?? file.external_id ?? file.file_name,
      cell: ({ row, getValue }) =>
        row.original.problem === "choose_meter" && onMeter ? (
          <MeterChoice
            file={row.original.file_name}
            onChoose={(meter) => onMeter(row.original.file_name, meter)}
          />
        ) : (
          <span title={row.original.file_name}>{String(getValue())}</span>
        ),
    },
    {
      id: "span",
      header: t("import.span"),
      accessorFn: (file) => spanText(file.first, file.last, locale),
    },
    {
      id: "state",
      header: t("users.state"),
      accessorFn: (file) => {
        if (!file.problem) return t(file.new + file.changed ? "import.ready" : "import.same");
        const text = explain({ field: null, code: file.problem }, t);
        return file.problem_row ? `${text} (${t("import.row", { row: file.problem_row })})` : text;
      },
      cell: ({ row, getValue }) => {
        const { problem, new: added, changed } = row.original;
        const open = problem === "unknown_layout" || problem === "choose_meter";
        const status = open ? "wait" : problem ? "fail" : added + changed ? "ok" : "info";
        return (
          <span className="flex items-center gap-2">
            <StatusBadge status={status}>{String(getValue())}</StatusBadge>
            {problem === "unknown_layout" && onDescribe && (
              <Button className="-my-1.5" onClick={() => onDescribe(row.original.file_name)}>
                {t("layout.describe")}
              </Button>
            )}
          </span>
        );
      },
    },
    count("new", t("import.new")),
    count("changed", t("import.changed")),
    count("not_arrived", t("import.notArrived")),
    ...(files.some((file) => file.incomplete) ? [count("incomplete", t("import.incomplete"))] : []),
    {
      id: "total",
      header: "MWh",
      accessorKey: "total_mwh",
      meta: { numeric: true },
      cell: ({ getValue }) => formatNumber(getValue() as number, locale, 1),
    },
  ];
  return (
    <DataTable
      name="import"
      toolbar={false}
      rows={files}
      columns={columns}
      rowId={(file) => String(files.indexOf(file))}
      empty={null}
    />
  );
}
