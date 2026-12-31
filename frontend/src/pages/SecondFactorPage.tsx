// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { SetUp } from "@/account/SecondFactor";
import { useLogout } from "@/api/auth";
import { useMeAgain } from "@/api/secondFactor";
import { Button } from "@/components/Button";
import { usePreferences } from "@/preferences";

/** In the place of the app while the organization requires a second factor and there is none. */
export function SecondFactorPage() {
  const { t } = usePreferences();
  const again = useMeAgain();
  const logout = useLogout();
  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex items-center gap-3">
          <img src="/favicon.svg" alt="" width={32} height={32} />
          <h1 className="text-lg font-semibold">{t("second.title")}</h1>
        </div>
        <div className="space-y-4 rounded border border-line bg-surface p-6">
          <p className="text-muted">{t("second.required")}</p>
          <SetUp onDone={() => void again()} />
        </div>
        <Button variant="ghost" className="mt-3" onClick={() => logout.mutate()}>
          {t("login.out")}
        </Button>
      </div>
    </main>
  );
}
