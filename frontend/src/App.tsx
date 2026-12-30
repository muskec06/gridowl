// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { type ReactNode, useEffect } from "react";
import { Route, Routes } from "react-router";
import { useMe } from "@/api/auth";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { ForecastPage } from "@/pages/ForecastPage";
import { GenerationPage } from "@/pages/GenerationPage";
import { JobsPage } from "@/pages/JobsPage";
import { LoginPage } from "@/pages/LoginPage";
import { MeterPage } from "@/pages/MeterPage";
import { MetersPage } from "@/pages/MetersPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { OffersPage } from "@/pages/OffersPage";
import { PlaceholderPage, type PlannedKey } from "@/pages/PlaceholderPage";
import { PlanPage } from "@/pages/PlanPage";
import { PlantPage } from "@/pages/PlantPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { TodayPage } from "@/pages/TodayPage";
import { HAD_STORED_LOCALE, usePreferences } from "@/preferences";
import { PAGES, type PageKey } from "@/shell/nav";
import { Shell } from "@/shell/Shell";

const BUILT: Partial<Record<PageKey, ReactNode>> = {
  forecast: <ForecastPage />,
  generation: <GenerationPage />,
  jobs: <JobsPage />,
  meters: <MetersPage />,
  offers: <OffersPage />,
  settings: <SettingsPage />,
  today: <TodayPage />,
};

/** Shows the app only to a signed-in user; the address is kept through the login page. */
function Guard({ children }: { children: ReactNode }) {
  const me = useMe();
  const { setLocale } = usePreferences();
  const locale = me.data?.locale;
  useEffect(() => {
    if (locale && !HAD_STORED_LOCALE) setLocale(locale);
  }, [locale, setLocale]);

  if (me.isPending) return <SkeletonRows />;
  if (me.isError) return <ErrorState onRetry={() => void me.refetch()} />;
  return me.data ? children : <LoginPage />;
}

export function App() {
  return (
    <Guard>
      <Routes>
        <Route element={<Shell />}>
          {PAGES.map((page) => (
            <Route
              key={page.key}
              path={page.path}
              element={BUILT[page.key] ?? <PlaceholderPage page={{ ...page, key: page.key as PlannedKey }} />}
            />
          ))}
          <Route path="/generation/:id/plan" element={<PlanPage />} />
          <Route path="/generation/:id" element={<PlantPage />} />
          <Route path="/meters/:id" element={<MeterPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </Guard>
  );
}
