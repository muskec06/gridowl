// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Archive } from "lucide-react";
import { useBackUpNow, useBackups } from "@/api/system";
import { Button } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { explainError } from "@/components/RecordForm";
import { formatDateTime, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

export function BackupCard() {
  const { t, locale } = usePreferences();
  const query = useBackups();
  const now = useBackUpNow();
  const toast = useToast();
  if (query.isPending) {
    return (
      <Card>
        <SkeletonRows rows={4} />
      </Card>
    );
  }
  if (query.isError) {
    return (
      <Card>
        <ErrorState onRetry={() => void query.refetch()} />
      </Card>
    );
  }
  const { on, late, busy, failed_at, backups } = query.data;
  const ask = () =>
    now.mutate(undefined, {
      onError: (error) => toast("fail", explainError(error, t)),
    });
  const hint = <EmptyState icon={Archive} title={t(on ? "backup.none" : "backup.off")} text={t("backup.hint")} />;
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3">
        <h2 className="text-base font-semibold">{t("backup.title")}</h2>
        {(on || late) && (
          <StatusBadge status={late ? "fail" : "ok"}>{t(late ? "backup.late" : "backup.good")}</StatusBadge>
        )}
        {on && (
          <span className="ml-auto">
            <Button onClick={ask} disabled={busy || now.isPending}>
              {t(busy ? "backup.busy" : "backup.now")}
            </Button>
          </span>
        )}
      </div>
      {failed_at && (
        <p role="alert" className="px-4 pt-3 text-fail">
          {t("backup.failed", { at: formatDateTime(failed_at, locale) })}
        </p>
      )}
      {backups.length === 0 ? (
        hint
      ) : (
        <DataTable
          name="backups"
          rows={backups}
          columns={[
            {
              id: "at",
              header: t("backup.at"),
              accessorKey: "at",
              cell: ({ row }) => formatDateTime(row.original.at, locale),
            },
            {
              id: "size",
              header: t("backup.size"),
              meta: { numeric: true },
              accessorKey: "size",
              cell: ({ row }) => formatNumber(row.original.size / 1e6, locale, 1),
            },
          ]}
          rowId={(row) => row.at}
          empty={null}
        />
      )}
      {backups.length > 0 && (
        <p className="border-t border-line px-4 py-3 text-xs text-muted">{t("backup.hint")}</p>
      )}
    </Card>
  );
}
