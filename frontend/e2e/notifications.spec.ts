// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("news in the top bar and by mail, and what a person wants to hear", async ({ page }) => {
  const login = { email: "forecast@example.com", password: "demo-only-password" };
  await page.request.post("/api/login", { data: login });
  await page.goto("/jobs");
  // the demo forecast for tomorrow was issued before the app started
  const bell = page.getByRole("button", { name: /okunmamış bildirim/ });
  await expect(bell).toBeVisible();
  await bell.click();
  const ready = page.getByRole("link", { name: /Tahmin (hazır|model olmadan)/ }).first();
  await expect(ready).toContainText("Demo Portfolio");
  await page.setViewportSize({ width: 1280, height: 700 });
  await page.screenshot({ path: `${SHOTS}/notifications-dark.png` });

  await expect
    .poll(async () => {
      const kept = await page.request.get("http://127.0.0.1:4174/mail/messages");
      return JSON.stringify(await kept.json());
    })
    .toContain('"to":"forecast@example.com","subject":"gridowl: ');

  await page.getByRole("button", { name: "Hepsini okundu say" }).click();
  await expect(page.getByRole("button", { name: "Bildirimler", exact: true })).toBeVisible();
  await ready.click();
  await expect(page).toHaveURL(/\/forecast\?day=/);

  await page.goto("/settings?tab=notifications");
  const wish = page.getByLabel("Tahmin hazır");
  await wish.click();
  await expect(page.getByText("Kaydedildi")).toBeVisible();
  await page.reload();
  await expect(wish).not.toBeChecked();
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300); // the colour change is animated
  await page.screenshot({ path: `${SHOTS}/notifications-light.png` });
  await wish.click();
  await expect(wish).toBeChecked();
});
