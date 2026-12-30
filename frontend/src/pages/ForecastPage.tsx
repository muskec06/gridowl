// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { RefreshCw } from "lucide-react";
import { useMe } from "@/api/auth";
import { useForecastDay, useIssue } from "@/api/forecast";
import { Button } from "@/components/Button";
import { explainError } from "@/components/RecordForm";
import { useToast } from "@/components/Toast";
import { DayForecast } from "@/forecast/DayForecast";
import { AccuracyCard, BacktestCard, ModelsCard } from "@/forecast/Quality";
import { useDeliveryDay } from "@/lib/day";
import { formatDay } from "@/lib/format";
import { useConsumptionUnit } from "@/masterData/useConsumptionUnit";
import { usePreferences } from "@/preferences";
import { Page } from "@/shell/Page";

function IssueButton({ unit, day }: { unit: number; day: string }) {
  const { t } = usePreferences();
  const toast = useToast();
  const issue = useIssue();
  const current = useForecastDay(unit, day).data;
  const canEdit = useMe().data?.role !== "viewer";
  if (!canEdit || !current?.can_issue) return null;
  return (
    <Button
      icon={RefreshCw}
      disabled={issue.isPending}
      onClick={() =>
        issue.mutate(
          { settlement_unit_id: unit, day },
          {
            onSuccess: () => toast("ok", t("forecast.issued")),
            onError: (error) => toast("fail", explainError(error, t)),
          },
        )
      }
    >
      {t(current.run ? "forecast.reissue" : "forecast.issue")}
    </Button>
  );
}

export function ForecastPage() {
  const { t, locale } = usePreferences();
  const [day] = useDeliveryDay();
  const { unit, picker, instead } = useConsumptionUnit();
  if (!unit) return <Page title={t("nav.forecast")}>{instead}</Page>;
  return (
    <Page
      title={t("nav.forecast")}
      subtitle={`${unit.name} · ${formatDay(day, locale)}`}
      actions={
        <>
          {picker}
          <IssueButton unit={unit.id} day={day} />
        </>
      }
    >
      <DayForecast unit={unit.id} day={day} />
      <AccuracyCard unit={unit.id} />
      <div className="grid items-start gap-4 2xl:grid-cols-2">
        <ModelsCard unit={unit.id} />
        <BacktestCard unit={unit.id} />
      </div>
    </Page>
  );
}
