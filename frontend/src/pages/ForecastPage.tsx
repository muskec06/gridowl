// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { RefreshCw, TrendingUp } from "lucide-react";
import { useSearchParams } from "react-router";
import { useMe } from "@/api/auth";
import { useForecastDay, useIssue } from "@/api/forecast";
import { type SettlementUnit, useCollection } from "@/api/masterData";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { INPUT_CLASS } from "@/components/Field";
import { explainError } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
import { DayForecast } from "@/forecast/DayForecast";
import { AccuracyCard, BacktestCard, ModelsCard } from "@/forecast/Quality";
import { useDeliveryDay } from "@/lib/day";
import { formatDay } from "@/lib/format";
import { usePreferences } from "@/preferences";
import { Card, Page } from "@/shell/Page";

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

/** One consumption unit at a time; which one is in the address. */
function useUnit(units: SettlementUnit[]) {
  const [params, setParams] = useSearchParams();
  const wanted = Number(params.get("unit"));
  const unit = units.find((u) => u.id === wanted) ?? units[0];
  const choose = (id: string) =>
    setParams(
      (now) => {
        now.set("unit", id);
        return now;
      },
      { replace: true },
    );
  return { unit, choose };
}

export function ForecastPage() {
  const { t, locale } = usePreferences();
  const [day] = useDeliveryDay();
  const query = useCollection("settlement-units");
  const units = query.data?.filter((u) => u.direction === "consumption") ?? [];
  const { unit, choose } = useUnit(units);

  if (query.isPending) return <SkeletonRows />;
  if (query.isError) return <ErrorState onRetry={() => void query.refetch()} />;
  if (!unit) {
    return (
      <Page title={t("nav.forecast")}>
        <Card>
          <EmptyState
            icon={TrendingUp}
            title={t("forecast.noUnit")}
            text={t("forecast.noUnitHint")}
          />
        </Card>
      </Page>
    );
  }
  return (
    <Page
      title={t("nav.forecast")}
      subtitle={`${unit.name} · ${formatDay(day, locale)}`}
      actions={
        <>
          {units.length > 1 && (
            <select
              aria-label={t("forecast.unit")}
              className={INPUT_CLASS}
              value={unit.id}
              onChange={(event) => choose(event.target.value)}
            >
              {units.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </select>
          )}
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
