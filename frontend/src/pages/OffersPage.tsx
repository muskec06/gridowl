// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { CalendarSearch, Copy, Pencil, SlidersHorizontal, TableProperties, TrendingUp } from "lucide-react";
import { useState } from "react";
import { useMe } from "@/api/auth";
import {
  type Offer,
  type OfferSettings,
  useCreateOffer,
  useOffers,
  useNearestOffer,
  useOfferSettings,
  useSaveOfferSettings,
} from "@/api/offers";
import { Button } from "@/components/Button";
import { Drawer } from "@/components/Drawer";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { explainError, RecordForm } from "@/components/RecordForm";
import { SkeletonRows } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
import { marketToday, useDeliveryDay } from "@/lib/day";
import { formatDay } from "@/lib/format";
import { useConsumptionUnit } from "@/masterData/useConsumptionUnit";
import { OfferEditor } from "@/offers/OfferEditor";
import { SystemNotices } from "@/notices/SystemNotices";
import { ResultCard } from "@/offers/ResultCard";
import { useVersions, Versions } from "@/offers/Versions";
import { usePreferences } from "@/preferences";
import { Card, Page } from "@/shell/Page";

const field = (name: keyof OfferSettings, label: string) => ({
  name,
  label,
  type: "number" as const,
  required: true,
});

function SettingsForm({ initial, onClose }: { initial: OfferSettings; onClose: () => void }) {
  const { t } = usePreferences();
  const toast = useToast();
  const save = useSaveOfferSettings();
  return (
    <RecordForm
      fields={[
        field("warn_forecast_percent", t("offer.warnForecast")),
        field("warn_week_percent", t("offer.warnWeek")),
      ]}
      initial={{ ...initial }}
      pending={save.isPending}
      error={save.error}
      onCancel={onClose}
      onSubmit={(values) =>
        save.mutate(values as unknown as OfferSettings, {
          onSuccess: () => {
            toast("ok", t("form.saved"));
            onClose();
          },
        })
      }
    />
  );
}

function SettingsButton() {
  const { t } = usePreferences();
  const [open, setOpen] = useState(false);
  const settings = useOfferSettings().data;
  return (
    <>
      <Button icon={SlidersHorizontal} disabled={!settings} onClick={() => setOpen(true)}>
        {t("offer.settings")}
      </Button>
      {open && settings && (
        <Drawer title={t("offer.settings")} onClose={() => setOpen(false)}>
          <SettingsForm initial={settings} onClose={() => setOpen(false)} />
        </Drawer>
      )}
    </>
  );
}

function DayOffers({ unit, day, offers }: { unit: number; day: string; offers: Offer[] }) {
  const { t, locale } = usePreferences();
  const toast = useToast();
  const create = useCreateOffer();
  const [, setDay] = useDeliveryDay();
  const nearest = useNearestOffer(unit, day, offers.length === 0).data?.day;
  const { offer, against, set } = useVersions(offers);
  const canEdit = useMe().data?.role !== "viewer" && day > marketToday();
  const make = (source: Offer["source"], from: { lots?: number[]; copy_of?: number } = {}) =>
    create.mutate(
      { settlement_unit_id: unit, day, source, ...from },
      {
        onSuccess: () => set("version", null),
        onError: (error) => toast("fail", explainError(error, t)),
      },
    );
  const buttons = canEdit && (
    <div className="flex flex-wrap gap-2">
      <Button icon={TrendingUp} disabled={create.isPending} onClick={() => make("forecast")}>
        {t("offer.make.forecast")}
      </Button>
      {offer ? (
        <Button icon={Copy} disabled={create.isPending} onClick={() => make("copy", { copy_of: offer.id })}>
          {t("offer.make.copy")}
        </Button>
      ) : (
        <Button
          icon={Pencil}
          disabled={create.isPending}
          onClick={() => make("manual", { lots: Array.from({ length: 24 }, () => 0) })}
        >
          {t("offer.make.manual")}
        </Button>
      )}
    </div>
  );
  if (!offer) {
    return (
      <>
        <Card>
          <EmptyState
            icon={TableProperties}
            title={t("page.offers.empty")}
            text={t(canEdit ? "offer.emptyAhead" : "offer.emptyPast")}
          />
          {buttons ? (
            <div className="flex justify-center pb-8">{buttons}</div>
          ) : (
            nearest && (
              <div className="flex justify-center pb-8">
                <Button icon={CalendarSearch} onClick={() => setDay(nearest)}>
                  {t("offer.nearest", { day: formatDay(nearest, locale) })}
                </Button>
              </div>
            )
          )}
        </Card>
        <ResultCard at={{ settlement_unit_id: unit, day }} />
      </>
    );
  }
  return (
    <>
      {buttons}
      <OfferEditor key={offer.id} offer={offer} against={against} />
      <SystemNotices
        at={{ settlement_unit_id: unit, day }}
        basis={String(offers.find((row) => row.state === "approved")?.id)}
      />
      <ResultCard at={{ settlement_unit_id: unit, day }} />
      <Versions offers={offers} />
    </>
  );
}

export function OffersPage() {
  const { t, locale } = usePreferences();
  const [day] = useDeliveryDay();
  const { unit, picker, instead } = useConsumptionUnit();
  const query = useOffers(unit?.id ?? 0, day);
  const canEdit = useMe().data?.role !== "viewer";
  if (!unit) return <Page title={t("nav.offers")}>{instead}</Page>;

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
    content = <DayOffers unit={unit.id} day={day} offers={query.data} />;
  }
  return (
    <Page
      title={t("nav.offers")}
      subtitle={`${unit.name} · ${formatDay(day, locale)}`}
      actions={
        <>
          {picker}
          {canEdit && <SettingsButton />}
        </>
      }
    >
      {content}
    </Page>
  );
}
