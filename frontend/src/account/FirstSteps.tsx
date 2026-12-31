// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { ArrowRight, CircleCheck, CircleDashed } from "lucide-react";
import { Link } from "react-router";
import { useMe } from "@/api/auth";
import { type FirstStep, useFirstSteps } from "@/api/offers";
import { StatusBadge } from "@/components/StatusBadge";
import { usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";

const PLACE: Record<FirstStep, string> = {
  party: "/settings?tab=parties",
  unit: "/settings?tab=settlement-units",
  site: "/settings?tab=sites",
  meter: "/meters",
  readings: "/meters",
  limits: "/offers",
  forecast: "/forecast",
  offer: "/offers",
};

/** What is missing until the first offer; gone once it is approved. */
export function FirstSteps() {
  const { t } = usePreferences();
  const steps = useFirstSteps().data;
  const viewer = useMe().data?.role === "viewer";
  if (!steps || viewer || steps.some(({ step, done }) => step === "offer" && done)) return null;
  const next = steps.find(({ done }) => !done);
  return (
    <Card>
      <div className="flex items-center gap-3 border-b border-line px-4 py-3">
        <div className="flex-1">
          <h2 className="text-base font-semibold">{t("first.title")}</h2>
          <p className="text-muted">{t("first.hint")}</p>
        </div>
        <StatusBadge status="info">
          {t("today.progress", { done: steps.filter(({ done }) => done).length, all: steps.length })}
        </StatusBadge>
      </div>
      <ol className="grid md:grid-cols-2">
        {steps.map((row) => {
          const Icon = row.done ? CircleCheck : CircleDashed;
          return (
            <li
              key={row.step}
              aria-current={row === next ? "step" : undefined}
              className={`flex gap-3 border-b border-l-2 border-b-line/60 px-4 py-3 ${
                row === next ? "border-l-accent bg-raised/50" : "border-l-transparent"
              }`}
            >
              <Icon
                size={18}
                aria-hidden
                className={`mt-0.5 shrink-0 ${row.done ? "text-ok" : "text-muted"}`}
              />
              <div className="flex-1">
                <Link
                  to={PLACE[row.step]}
                  className={`hover:underline ${row === next ? "font-semibold" : ""}`}
                >
                  {t(`first.${row.step}`)}
                </Link>
                <p className="text-xs text-muted">{t(`first.${row.step}.hint`)}</p>
              </div>
              {row === next && <ArrowRight size={18} aria-hidden className="text-accent" />}
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
