// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("what is done for a day and what is due next", async ({ page }) => {
  const login = { email: "forecast@example.com", password: "demo-only-password" };
  await page.request.post("/api/login", { data: login });
  // two days ahead: another check makes tomorrow's offer
  const day = new Date(Date.now() + 3 * 3_600_000 + 2 * 86_400_000).toISOString().slice(0, 10);
  await page.goto(`/?day=${day}`);
  await expect(page.getByRole("heading", { name: "Demo Portfolio" })).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: "Tahmin üretildi" })).toContainText(
    "Tamam",
  );
  // in percent, as on the forecast page: a few, not hundreds
  await expect(page.getByText(/^\d{1,2},\d%$/)).toBeVisible();
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.screenshot({ path: `${SHOTS}/today-dark.png` });

  await page.getByRole("button", { name: "Hedef saatler" }).click();
  await page.getByLabel("Teklif onaylandı").fill("11:40");
  await page.getByRole("button", { name: "Kaydet" }).click();
  await expect(page.getByText("Kaydedildi")).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: "Teklif onaylandı" })).toContainText(
    /11:40|kaldı|gecikti/,
  );
  await page.getByRole("button", { name: "Kapat" }).first().click();
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300); // the colour change is animated
  await page.screenshot({ path: `${SHOTS}/today-light.png` });

  await page.getByRole("link", { name: "Teklif hazırlandı" }).click();
  await expect(page).toHaveURL(new RegExp(`/offers\\?day=${day}`));
});
