// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { ArrowLeft, Pencil } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";
import { useMe } from "@/api/auth";
import { type Meter, useCollection } from "@/api/masterData";
import { Button } from "@/components/Button";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { useColumns } from "@/masterData/collections";
import { RecordDrawer } from "@/masterData/RecordDrawer";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { usePreferences } from "@/preferences";
import { Card, Page } from "@/shell/Page";

function Details({ meter }: { meter: Meter }) {
  const columns = useColumns("meters").slice(1);
  return (
    <dl className="grid grid-cols-2 gap-x-6 gap-y-4 p-4 lg:grid-cols-4">
      {columns.map((column) => {
        const read = (column as { accessorFn: (row: Meter, i: number) => unknown }).accessorFn;
        return (
          <div key={column.id}>
            <dt className="text-xs text-muted">{String(column.header)}</dt>
            <dd className="mt-0.5">{String(read(meter, 0) ?? "–")}</dd>
          </div>
        );
      })}
    </dl>
  );
}

export function MeterPage() {
  const { t } = usePreferences();
  const id = Number(useParams().id);
  const meters = useCollection("meters");
  const canEdit = useMe().data?.role !== "viewer";
  const [editing, setEditing] = useState(false);

  if (meters.isPending) return <SkeletonRows />;
  if (meters.isError) return <ErrorState onRetry={() => void meters.refetch()} />;
  const meter = meters.data.find((m) => m.id === id);
  if (!meter) return <NotFoundPage />;
  return (
    <Page
      title={meter.name}
      back={
        <Link to="/meters" className="inline-flex items-center gap-1 text-muted hover:text-ink">
          <ArrowLeft size={14} aria-hidden />
          {t("nav.meters")}
        </Link>
      }
      actions={
        canEdit && (
          <Button icon={Pencil} onClick={() => setEditing(true)}>
            {t("form.edit")}
          </Button>
        )
      }
    >
      <Card>
        <Details meter={meter} />
      </Card>
      {editing && (
        <RecordDrawer collection="meters" record={meter} onClose={() => setEditing(false)} />
      )}
    </Page>
  );
}
