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
import { MarketPage } from "@/pages/MarketPage";
import { MeterPage } from "@/pages/MeterPage";
import { MetersPage } from "@/pages/MetersPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { OffersPage } from "@/pages/OffersPage";
import { PaymentsPage } from "@/pages/PaymentsPage";
import { PlanPage } from "@/pages/PlanPage";
import { PlantPage } from "@/pages/PlantPage";
import { ReportPage } from "@/pages/ReportPage";
import { SecondFactorPage } from "@/pages/SecondFactorPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { ImbalancePage } from "@/pages/ImbalancePage";
import { SettlementPage } from "@/pages/SettlementPage";
import { ShadowPage } from "@/pages/ShadowPage";
import { TodayPage } from "@/pages/TodayPage";
import { WelcomePage } from "@/pages/WelcomePage";
import { HAD_STORED_LOCALE, usePreferences } from "@/preferences";
import { PAGES, type PageKey } from "@/shell/nav";
import { Shell } from "@/shell/Shell";

const CONTENT: Record<PageKey, ReactNode> = {
  forecast: <ForecastPage />,
  generation: <GenerationPage />,
  jobs: <JobsPage />,
  market: <MarketPage />,
  meters: <MetersPage />,
  offers: <OffersPage />,
  payments: <PaymentsPage />,
  report: <ReportPage />,
  settings: <SettingsPage />,
  imbalance: <ImbalancePage />,
  settlement: <SettlementPage />,
  shadow: <ShadowPage />,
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
  if (!me.data) return <LoginPage />;
  return me.data.second_factor_needed ? <SecondFactorPage /> : children;
}

function SignedIn() {
  return (
    <Guard>
      <Routes>
        <Route element={<Shell />}>
          {PAGES.map((page) => (
            <Route key={page.key} path={page.path} element={CONTENT[page.key]} />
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

export function App() {
  return (
    <Routes>
      <Route path="/welcome" element={<WelcomePage />} />
      <Route path="*" element={<SignedIn />} />
    </Routes>
  );
}
