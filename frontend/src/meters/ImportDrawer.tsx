// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Trash2 } from "lucide-react";
import { useState } from "react";
import { useDeleteLayout, useLayouts, useMeterImport } from "@/api/imports";
import { Button, IconButton } from "@/components/Button";
import { Drawer } from "@/components/Drawer";
import { ErrorState } from "@/components/ErrorState";
import { FileDrop } from "@/components/FileDrop";
import { explainError } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
import { usePreferences } from "@/preferences";
import { FileTable } from "./FileTable";
import { LayoutForm } from "./LayoutForm";

/** The layouts people described; a wrong one is deleted and described again. */
function Layouts() {
  const { t } = usePreferences();
  const toast = useToast();
  const layouts = useLayouts().data;
  const remove = useDeleteLayout();
  if (!layouts?.length) return null;
  return (
    <div className="flex flex-wrap items-center gap-2 text-muted">
      {t("layout.known")}:
      {layouts.map(({ id, name }) => (
        <span key={id} className="flex items-center rounded border border-line pl-2 text-ink">
          {name}
          <IconButton
            icon={Trash2}
            label={t("layout.delete", { name })}
            disabled={remove.isPending}
            onClick={() =>
              remove.mutate(id, { onError: (error) => toast("fail", explainError(error, t)) })
            }
          />
        </span>
      ))}
    </div>
  );
}

/** Drop workbooks → see what they change → store. */
export function ImportDrawer({ onClose }: { onClose: () => void }) {
  const { t } = usePreferences();
  const toast = useToast();
  const [files, setFiles] = useState<File[]>([]);
  const [meters, setMeters] = useState<Record<string, number>>({});
  const [describing, setDescribing] = useState<File | null>(null);
  const request = useMeterImport();
  const report = request.data;
  const good = report?.files.filter((file) => !file.problem) ?? [];
  const hours = good.reduce((sum, file) => sum + file.new + file.changed, 0);

  const preview = (chosen: File[], known: Record<string, number>) => {
    setFiles(chosen);
    setMeters(known);
    request.mutate({ files: chosen, confirm: false, meters: known });
  };
  const store = () =>
    request.mutate(
      { files, confirm: true, meters },
      {
        onSuccess: () => {
          toast("ok", t("import.done", { hours }));
          onClose();
        },
      },
    );

  if (describing) {
    const done = (saved: boolean) => {
      setDescribing(null);
      if (saved) preview(files, meters);
    };
    return (
      <Drawer title={`${t("layout.title")}: ${describing.name}`} onClose={onClose} width="wide">
        <LayoutForm file={describing} onDone={done} />
      </Drawer>
    );
  }
  return (
    <Drawer title={t("import.title")} onClose={onClose} width="wide">
      <div className="flex min-h-full flex-col">
        <div className="flex-1 space-y-4 p-4">
          <FileDrop
            label={t("import.drop")}
            hint={t("import.hint")}
            accept=".xlsx"
            disabled={request.isPending}
            onFiles={(chosen) => preview(chosen, {})}
          />
          <Layouts />
          {request.isPending && <SkeletonRows rows={3} />}
          {request.isError && (
            <ErrorState onRetry={files.length ? () => preview(files, meters) : undefined} />
          )}
          {report && !request.isPending && (
            <div className="rounded border border-line">
              <FileTable
                files={report.files}
                onDescribe={(name) =>
                  setDescribing(files.find((file) => file.name === name) ?? null)
                }
                onMeter={(name, meter) => preview(files, { ...meters, [name]: meter })}
              />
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
