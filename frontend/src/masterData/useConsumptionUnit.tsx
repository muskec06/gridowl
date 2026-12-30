// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Layers } from "lucide-react";
import { useSearchParams } from "react-router";
import { useCollection } from "@/api/masterData";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { INPUT_CLASS } from "@/components/Field";
import { SkeletonRows } from "@/components/Skeleton";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

/** The consumption unit a page is about; which one is in the address. `picker` appears when there
 * is a choice, `instead` is what to show while there is no unit. */
export function useConsumptionUnit() {
  const { t } = usePreferences();
  const [params, setParams] = useSearchParams();
  const query = useCollection("settlement-units");
  const units = query.data?.filter((u) => u.direction === "consumption") ?? [];
  const unit = units.find((u) => u.id === Number(params.get("unit"))) ?? units[0];

  let instead = <SkeletonRows />;
  if (query.isError) instead = <ErrorState onRetry={() => void query.refetch()} />;
  else if (query.data) {
    instead = (
      <EmptyState icon={Layers} title={t("forecast.noUnit")} text={t("forecast.noUnitHint")} />
    );
  }
  const choose = (id: string) =>
    setParams(
      (now) => {
        now.set("unit", id);
        return now;
      },
      { replace: true },
    );
  const picker = units.length > 1 && unit && (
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
  );
  return { unit, picker, instead: <Card>{instead}</Card> };
}
