// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { useState } from "react";
import { type FileReport, useMeterImport } from "@/api/imports";
import { Button } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { Drawer } from "@/components/Drawer";
import { ErrorState } from "@/components/ErrorState";
import { FileDrop } from "@/components/FileDrop";
import { explain } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { formatMonth, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";

const count = (id: "new" | "changed" | "not_arrived", label: string) => ({
  id,
  header: label,
  accessorKey: id,
  meta: { numeric: true },
});

function FileTable({ files }: { files: FileReport[] }) {
  const { t, locale } = usePreferences();
  const columns: ColumnDef<FileReport, unknown>[] = [
    {
      id: "meter",
      header: t("md.meter"),
      accessorFn: (file) => file.meter_name ?? file.external_id ?? file.file_name,
      cell: ({ row, getValue }) => <span title={row.original.file_name}>{String(getValue())}</span>,
    },
    {
      id: "month",
      header: t("import.month"),
      accessorFn: (file) =>
        file.year && file.month ? formatMonth(file.year, file.month, locale) : null,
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
        const status = problem ? "fail" : added + changed ? "ok" : "info";
        return <StatusBadge status={status}>{String(getValue())}</StatusBadge>;
      },
    },
    count("new", t("import.new")),
    count("changed", t("import.changed")),
    count("not_arrived", t("import.notArrived")),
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

/** Drop workbooks → see what they change → store. */
export function ImportDrawer({ onClose }: { onClose: () => void }) {
  const { t } = usePreferences();
  const toast = useToast();
  const [files, setFiles] = useState<File[]>([]);
  const request = useMeterImport();
  const report = request.data;
  const good = report?.files.filter((file) => !file.problem) ?? [];
  const hours = good.reduce((sum, file) => sum + file.new + file.changed, 0);

  const preview = (chosen: File[]) => {
    setFiles(chosen);
    request.mutate({ files: chosen, confirm: false });
  };
  const store = () =>
    request.mutate(
      { files, confirm: true },
      {
        onSuccess: () => {
          toast("ok", t("import.done", { hours }));
          onClose();
        },
      },
    );

  return (
    <Drawer title={t("import.title")} onClose={onClose} width="wide">
      <div className="flex min-h-full flex-col">
        <div className="flex-1 space-y-4 p-4">
          <FileDrop
            label={t("import.drop")}
            hint={t("import.hint")}
            accept=".xlsx"
            disabled={request.isPending}
            onFiles={preview}
          />
          {request.isPending && <SkeletonRows rows={3} />}
          {request.isError && (
            <ErrorState onRetry={files.length ? () => preview(files) : undefined} />
          )}
          {report && !request.isPending && (
            <div className="rounded border border-line">
              <FileTable files={report.files} />
            </div>
          )}
        </div>
        <div className="sticky bottom-0 flex items-center justify-end gap-2 border-t border-line bg-surface p-4">
          {report && (
            <span className="mr-auto text-muted">
              {t("import.summary", { good: good.length, all: report.files.length, hours })}
            </span>
          )}
          <Button onClick={onClose}>{t("form.cancel")}</Button>
          <Button variant="primary" disabled={!hours || request.isPending} onClick={store}>
            {t("import.store")}
          </Button>
        </div>
      </div>
    </Drawer>
  );
}
