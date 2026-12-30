// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("tomorrow's forecast, how good the last ones were, and doing it again", async ({ page }) => {
  // the second demo organization has readings, a model and two weeks of forecasts
  const login = { email: "forecast@example.com", password: "demo-only-password" };
  await page.request.post("/api/login", { data: login });

  await page.goto("/forecast");
  await expect(page.getByRole("img", { name: "Tahmin, MWh" })).toBeVisible();
  await expect(page.getByText("Model sürümü")).toBeVisible();
  await expect(page.getByRole("heading", { name: /Son 30 günün hataları/ })).toBeVisible();
  await expect(page.getByText(/daha az hata/)).toBeVisible();
  await page.getByRole("button", { name: "Yeniden üret" }).click();
  await expect(page.getByText("Tahmin üretildi")).toBeVisible();
  await page.getByRole("button", { name: "Kapat" }).click();

  // a past day has readings beside the forecast
  const past = new Date(Date.now() - 3 * 86_400_000).toISOString().slice(0, 10);
  await page.goto(`/forecast?day=${past}`);
  await expect(page.getByText("24 ölçülen saat")).toBeVisible();
  await expect(page.locator("canvas")).toHaveCount(2);
  await page.setViewportSize({ width: 1280, height: 2100 });
  await page.screenshot({ path: `${SHOTS}/forecast-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.waitForTimeout(300); // the colour change is animated
  await page.screenshot({ path: `${SHOTS}/forecast-light.png` });
});

test("an organization without readings is told what is missing", async ({ page }) => {
  await page.goto("/forecast");
  await expect(page.getByText("Henüz tahmin yok")).toBeVisible();
  await expect(page.getByText("Henüz model yok")).toBeVisible();
});
