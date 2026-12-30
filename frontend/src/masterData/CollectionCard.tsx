// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { Pencil, Plus } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import { type CollectionName, type Collections, useCollection } from "@/api/masterData";
import { Button, IconButton } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { PAGE_ICON } from "@/shell/nav";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";
import { COLLECTIONS, useColumns } from "./collections";
import { RecordDrawer } from "./RecordDrawer";

interface CollectionCardProps<N extends CollectionName> {
  collection: N;
  linkTo?: (id: number) => string;
  /** Who may add and edit; operators by default. */
  canEdit?: boolean;
  /** Columns after the fields of the record. */
  extra?: ColumnDef<Collections[N], unknown>[];
}

/** Table of one master data collection with add and edit for operators. */
export function CollectionCard<N extends CollectionName>(props: CollectionCardProps<N>) {
  const { collection, linkTo, extra = [] } = props;
  const { t } = usePreferences();
  const operator = useMe().data?.role !== "viewer";
  const canEdit = props.canEdit ?? operator;
  const records = useCollection(collection);
  const columns = [...useColumns(collection, linkTo), ...extra];
  const [open, setOpen] = useState<Collections[N] | "new" | null>(null);
  const spec = COLLECTIONS[collection];

  const add = canEdit && (
    <Button variant="primary" icon={Plus} onClick={() => setOpen("new")}>
      {t(spec.add)}
    </Button>
  );
  const withEdit = canEdit
    ? [
        ...columns,
        {
          id: "edit",
          header: t("form.edit"),
          meta: { action: true },
          cell: ({ row }: { row: { original: Collections[N] } }) => (
            <IconButton
              icon={Pencil}
              label={t("form.edit")}
              className="-my-1.5"
              onClick={() => setOpen(row.original)}
            />
          ),
        },
      ]
    : columns;

  let content = <SkeletonRows />;
  if (records.isError) content = <ErrorState onRetry={() => void records.refetch()} />;
  else if (records.data) {
    content = (
      <DataTable
        name={collection}
        rows={records.data as Collections[N][]}
        columns={withEdit}
        rowId={(row) => String(row.id)}
        empty={
          <EmptyState
            icon={PAGE_ICON[collection]}
            title={t("md.empty")}
            text={t("md.emptyHint")}
            action={add}
          />
        }
      />
    );
  }
  return (
    <Card>
      <div className="flex min-h-14 items-center justify-between border-b border-line px-4 py-2">
        <h2 className="text-base font-semibold">{t(spec.title)}</h2>
        {!!records.data?.length && add}
      </div>
      {content}
      {open && (
        <RecordDrawer
          collection={collection}
          record={open === "new" ? null : open}
          onClose={() => setOpen(null)}
        />
      )}
    </Card>
  );
}
