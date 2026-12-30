// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { ArrowLeft, CalendarClock, Copy, Gauge, History, Pencil } from "lucide-react";
import { Link, useParams, useSearchParams } from "react-router";
import { useMe } from "@/api/auth";
import { type Plan, useCreatePlan, usePlans } from "@/api/generation";
import { type Plant, useCollection } from "@/api/masterData";
import { useInstructions } from "@/api/systemNotice";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { explainError } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { PlanEditor } from "@/generation/PlanEditor";
import { marketToday, useDayLink, useDeliveryDay } from "@/lib/day";
import { formatDateTime, formatDay, formatNumber } from "@/lib/format";
import { InstructionsCard } from "@/notices/InstructionsCard";
import { SystemNotices } from "@/notices/SystemNotices";
import { STATE } from "@/offers/OfferEditor";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { usePreferences } from "@/preferences";
import { Card, Page } from "@/shell/Page";

/** The version shown is in the address; the newest one when it says nothing. */
function useVersion(plans: Plan[]) {
  const [params, setParams] = useSearchParams();
  const shown = plans.find((plan) => plan.version === Number(params.get("version"))) ?? plans[0];
  const show = (version: number | null) =>
    setParams(
      (now) => {
        if (version === null) now.delete("version");
        else now.set("version", String(version));
        return now;
      },
      { replace: true },
    );
  return { shown, show };
}

interface VersionsProps {
  plans: Plan[];
  shown: Plan;
  onShow: (version: number) => void;
}

function Versions({ plans, shown, onShow }: VersionsProps) {
  const { t, locale } = usePreferences();
  const head = "px-4 py-2 text-left font-normal";
  return (
    <Card className="overflow-x-auto">
      <h2 className="border-b border-line px-4 py-3 text-base font-semibold">
        {t("offer.versions")}
      </h2>
      <table className="w-full">
        <thead className="text-xs text-muted">
          <tr className="border-b border-line">
            <th className={head}>{t("forecast.version")}</th>
            <th className={head}>{t("forecast.state")}</th>
            <th className={head}>{t("offer.source")}</th>
            <th className={`${head} text-right`}>MWh</th>
            <th className={head}>{t("offer.madeBy")}</th>
            <th className={head}>{t("offer.approvedBy")}</th>
          </tr>
        </thead>
        <tbody>
          {plans.map((plan) => (
            <tr key={plan.id} className={plan === shown ? "bg-raised" : ""}>
              <td className="px-4 py-2">
                <button
                  type="button"
                  aria-pressed={plan === shown}
                  className="font-medium text-accent hover:underline"
                  onClick={() => onShow(plan.version)}
                >
                  {t("offer.version", { version: plan.version })}
                </button>
              </td>
              <td className="px-4 py-2">
                <StatusBadge status={STATE[plan.state]}>{t(`offer.${plan.state}`)}</StatusBadge>
              </td>
              <td className="px-4 py-2">{t(`plan.from.${plan.source}`)}</td>
              <td className="px-4 py-2 text-right tabular-nums">
                {formatNumber(plan.total_mwh, locale, 1)}
              </td>
              <td className="whitespace-nowrap px-4 py-2">
                {`${plan.created_by ?? "–"}, ${formatDateTime(plan.created_at, locale)}`}
              </td>
              <td className="whitespace-nowrap px-4 py-2">
                {plan.approved_at
                  ? `${plan.approved_by ?? "–"}, ${formatDateTime(plan.approved_at, locale)}`
                  : "–"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

interface DayPlansProps {
  plant: Plant;
  day: string;
  plans: Plan[];
  /** MW per hour by which instructions move the plan. */
  change?: number[];
}

function DayPlans({ plant, day, plans, change }: DayPlansProps) {
  const { t } = usePreferences();
  const toast = useToast();
  const create = useCreatePlan();
  const { shown, show } = useVersion(plans);
  const canEdit = useMe().data?.role !== "viewer" && day > marketToday();
  const make = (source: Plan["source"], copyOf?: number) =>
    create.mutate(
      { plant_id: plant.id, day, source, copy_of: copyOf },
      {
        onSuccess: () => show(null),
        onError: (error) => toast("fail", explainError(error, t)),
      },
    );
  const buttons = canEdit && (
    <div className="flex flex-wrap gap-2">
      <Button icon={Gauge} disabled={create.isPending} onClick={() => make("available")}>
        {t("plan.make.available")}
      </Button>
      <Button icon={History} disabled={create.isPending} onClick={() => make("yesterday")}>
        {t("plan.make.yesterday")}
      </Button>
      {shown ? (
        <Button icon={Copy} disabled={create.isPending} onClick={() => make("copy", shown.id)}>
          {t("offer.make.copy")}
        </Button>
      ) : (
        <Button icon={Pencil} disabled={create.isPending} onClick={() => make("manual")}>
          {t("offer.make.manual")}
        </Button>
      )}
    </div>
  );
  if (!shown) {
    return (
      <Card>
        <EmptyState
          icon={CalendarClock}
          title={t("plan.empty")}
          text={t(canEdit ? "plan.emptyAhead" : "plan.emptyPast")}
        />
        {buttons && <div className="flex justify-center pb-8">{buttons}</div>}
      </Card>
    );
  }
  return (
    <>
      {buttons}
      <PlanEditor key={shown.id} plan={shown} plant={plant} change={change} />
      <Versions plans={plans} shown={shown} onShow={show} />
    </>
  );
}

export function PlanPage() {
  const { t, locale } = usePreferences();
  const id = Number(useParams().id);
  const [day] = useDeliveryDay();
  const dayLink = useDayLink();
  const plants = useCollection("plants");
  const query = usePlans(id, day);
  const unit = plants.data?.find((p) => p.id === id)?.settlement_unit_id ?? 0;
  const told = useInstructions({ settlement_unit_id: unit, day }, unit > 0).data;
  if (plants.isPending) return <SkeletonRows />;
  if (plants.isError) return <ErrorState onRetry={() => void plants.refetch()} />;
  const plant = plants.data.find((p) => p.id === id);
  if (!plant) return <NotFoundPage />;

  let content = (
    <Card>
      <SkeletonRows rows={8} />
    </Card>
  );
  if (query.isError) {
    content = (
      <Card>
        <ErrorState onRetry={() => void query.refetch()} />
      </Card>
    );
  } else if (query.data) {
    const approved = query.data.find((plan) => plan.state === "approved");
    content = (
      <>
        <DayPlans
          plant={plant}
          day={day}
          plans={query.data}
          // of a unit with several plants nobody can say which one follows
          change={told && told.items.length > 0 && told.plants === 1 ? told.change : undefined}
        />
        {told && <InstructionsCard found={told} />}
        {plant.settlement_unit_id !== null && plant.schedule_notification && (
          <SystemNotices
            at={{ settlement_unit_id: plant.settlement_unit_id, day }}
            basis={String(approved?.id)}
          />
        )}
      </>
    );
  }
  return (
    <Page
      title={t("plan.plan")}
      subtitle={`${plant.name} · ${formatDay(day, locale)}`}
      back={
        <Link
          to={dayLink(`/generation/${id}`)}
          className="inline-flex items-center gap-1 text-muted hover:text-ink"
        >
          <ArrowLeft size={14} aria-hidden />
          {plant.name}
        </Link>
      }
    >
      {content}
    </Page>
  );
}
