// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("the forecast job makes the weather of a site fresh", async ({ page }) => {
  await page.goto("/jobs");
  const job = page.getByRole("table").first().getByRole("row", { name: /Hava tahminini al/ });
  await expect(job.getByRole("button", { name: "Geçmişi doldur" })).toHaveCount(0);
  await job.getByRole("button", { name: "Şimdi çalıştır" }).click();
  await expect(job.getByText("Tamam")).toBeVisible({ timeout: 15_000 });
  await page.goto("/settings?tab=sites");
  const site = page.getByRole("row", { name: /Demo District/ });
  await expect(site.getByText(/^\d\d\.\d\d\.\d{4} \d\d:\d\d$/).first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/sites-dark.png` });
});
