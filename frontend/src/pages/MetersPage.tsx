// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { ColumnDef } from "@tanstack/react-table";
import { FileSpreadsheet } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import { type Meter, useCollection } from "@/api/masterData";
import { useMeterStatus } from "@/api/readings";
import { Button } from "@/components/Button";
import { DateRangePicker } from "@/components/DateRangePicker";
import { formatDateTime } from "@/lib/format";
import { useDayRange } from "@/lib/range";
import { CollectionCard } from "@/masterData/CollectionCard";
import { ImportDrawer } from "@/meters/ImportDrawer";
import { LateMeters } from "@/meters/LateMeters";
import { Portfolio } from "@/meters/Portfolio";
import { usePreferences } from "@/preferences";
import { Page } from "@/shell/Page";

function useLastReading(): ColumnDef<Meter, unknown> {
  const { t, locale } = usePreferences();
  const status = useMeterStatus().data;
  return {
    id: "last",
    header: t("readings.last"),
    accessorFn: (meter) => status?.find((row) => row.meter_id === meter.id)?.last_hour,
    cell: ({ getValue }) => {
      const hour = getValue() as string | null | undefined;
      return hour ? formatDateTime(hour, locale) : "–";
    },
  };
}

export function MetersPage() {
  const { t } = usePreferences();
  const canEdit = useMe().data?.role !== "viewer";
  const [importing, setImporting] = useState(false);
  const [range, setRange] = useDayRange();
  const meters = useCollection("meters").data ?? [];
  const lastReading = useLastReading();
  return (
    <Page
      title={t("nav.meters")}
      actions={
        canEdit && (
          <Button icon={FileSpreadsheet} onClick={() => setImporting(true)}>
            {t("import.title")}
          </Button>
        )
      }
    >
      {meters.length > 0 && (
        <>
          <DateRangePicker range={range} onChange={setRange} />
          <LateMeters />
          <Portfolio meters={meters} range={range} />
        </>
      )}
      <CollectionCard
        collection="meters"
        linkTo={(id) => `/meters/${id}`}
        extra={[lastReading]}
      />
      {importing && <ImportDrawer onClose={() => setImporting(false)} />}
    </Page>
  );
}
