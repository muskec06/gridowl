// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Download, Save, Trash2 } from "lucide-react";
import { useState } from "react";
import {
  useGivenFile,
  useGivenOffer,
  usePutGiven,
  useShadowFile,
} from "@/api/shadow";
import { Button } from "@/components/Button";
import { DateField } from "@/components/DateField";
import { Drawer } from "@/components/Drawer";
import { ErrorState } from "@/components/ErrorState";
import { INPUT_CLASS } from "@/components/Field";
import { FileDrop } from "@/components/FileDrop";
import { HourGrid, TENTHS } from "@/components/HourGrid";
import { explainError } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
import { formatMonth } from "@/lib/format";
import { usePreferences } from "@/preferences";

const HOURS = 24;

/** The hours of one day; the caller gives a key per day and stored state. */
function DayForm({ lots, busy, onSave }: {
  lots: number[] | null;
  busy: boolean;
  onSave: (lots: number[] | null) => void;
}) {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const stored = Array.from({ length: HOURS }, (_, i) =>
    lots ? (lots[i]! / 10).toFixed(1).replace(".", locale === "tr" ? "," : ".") : "",
  );
  const [mwh, setMwh] = useState(stored);
  const values = mwh.map((text) => (TENTHS.accept(text) ? TENTHS.read(text) : null));
  const changed = mwh.map((text, i) => text !== stored[i]);
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <Button
          variant="primary"
          icon={Save}
          disabled={!changed.includes(true) || values.includes(null) || busy}
          onClick={() => onSave(values.map((value) => Math.round(value! * 10)))}
        >
          {t("form.save")}
        </Button>
        {lots && (
          <Button icon={Trash2} disabled={busy} onClick={() => onSave(null)}>
            {t("shadow.remove")}
          </Button>
        )}
      </div>
      <div className="rounded border border-line">
        <HourGrid
          caption={t("shadow.given")}
          header="MWh"
          values={mwh}
          format={TENTHS}
          onChange={setMwh}
          onBadPaste={() => toast("fail", t("plan.badPaste"))}
          changed={changed}
          marked={new Map()}
          columns={[]}
        />
      </div>
    </div>
  );
}

/** What was really offered, by hand for a day or by workbook for a month. */
export function GivenDrawer(props: {
  unitId: number;
  day: string;
  period: string;
  onClose: () => void;
}) {
  const { unitId, period, onClose } = props;
  const { t, locale } = usePreferences();
  const toast = useToast();
  const [day, setDay] = useState(props.day);
  const query = useGivenOffer(unitId, day);
  // here and not in the form, which is made anew once the day is stored
  const put = usePutGiven();
  const blank = useShadowFile();
  const upload = useGivenFile();
  const failed = (error: Error) => toast("fail", explainError(error, t));
  const save = (next: number[] | null) =>
    put.mutate(
      { settlement_unit_id: unitId, day, lots: next },
      {
        onSuccess: () => toast("ok", t(next ? "form.saved" : "shadow.removed")),
        onError: failed,
      },
    );
  const month = formatMonth(Number(period.slice(0, 4)), Number(period.slice(5, 7)), locale);

  let form = <SkeletonRows rows={8} />;
  if (query.isError) form = <ErrorState onRetry={() => void query.refetch()} />;
  else if (query.data) {
    const { lots } = query.data;
    form = (
      <DayForm
        key={`${day}:${lots?.join() ?? ""}`}
        lots={lots}
        busy={put.isPending}
        onSave={save}
      />
    );
  }
  return (
    <Drawer title={t("shadow.drawer")} onClose={onClose}>
      <div className="space-y-6 p-4">
        <p className="text-muted">{t("shadow.drawerNote")}</p>
        <section className="space-y-3">
          <h3 className="font-medium">{t("shadow.oneMonth")}</h3>
          <p className="text-muted">{t("shadow.monthHint")}</p>
          <Button
            icon={Download}
            disabled={blank.isPending}
            onClick={() => blank.mutate({ unitId, period, blank: true }, { onError: failed })}
          >
            {t("shadow.template", { month })}
          </Button>
          <FileDrop
            label={t("shadow.drop")}
            hint={t("shadow.dropHint")}
            accept=".xlsx"
            disabled={upload.isPending}
            onFiles={([file]) =>
              upload.mutate(
                { unitId, file: file! },
                { onSuccess: (read) => toast("ok", t("shadow.imported", { ...read })), onError: failed },
              )
            }
          />
        </section>
        <section className="space-y-3">
          <h3 className="font-medium">{t("shadow.oneDay")}</h3>
          <DateField
            aria-label={t("shadow.day")}
            className={INPUT_CLASS}
            value={day}
            onChange={(next) => next && setDay(next)}
          />
          {form}
        </section>
      </div>
    </Drawer>
  );
}
