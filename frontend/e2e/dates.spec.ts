// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test.use({ locale: "en-US" }); // the browser's language does not turn day and month around

test("a day is typed or picked the way the app writes it", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("gridowl.locale", "tr"));
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/offers?day=2027-01-03");
  const day = page.getByLabel("Tarih seç").first();
  await expect(day).toHaveValue("03.01.2027");
  await day.fill("5.1.2027");
  await expect(page).toHaveURL(/day=2027-01-05/);
  await page.getByRole("button", { name: "Takvimi aç" }).click();
  await expect(page.getByRole("button", { name: /^1 Ocak 2027 Cuma, Yılbaşı/ })).toBeVisible();
  await expect(page.getByRole("button", { name: "5 Ocak 2027 Salı" })).toBeFocused();
  await page.screenshot({ path: `${SHOTS}/calendar-dark.png` });
  await page.keyboard.press("PageDown");
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/day=2027-02-06/);
  await expect(day).toHaveValue("06.02.2027");

  // inside a drawer, near the edge of the window
  await page.goto("/settings?tab=holidays");
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.getByRole("button", { name: "Gün değiştir" }).click();
  const drawer = page.getByRole("dialog");
  await drawer.getByRole("button", { name: "Takvimi aç" }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/calendar-light.png` });
  await page.keyboard.press("Escape");
  await expect(drawer.getByRole("button", { name: "Önceki ay" })).toBeHidden();
  await expect(drawer).toBeVisible(); // only the calendar closed
});
