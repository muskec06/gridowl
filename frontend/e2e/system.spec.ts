// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("the state of the installation", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1100 });
  await page.goto("/settings?tab=system");
  await expect(page.getByText("Yedekleme kurulu değil")).toBeVisible();
  await expect(page.getByText("Zamanlayıcı")).toBeVisible();
  await expect(page.getByText("Durdu")).toHaveCount(0);
  // the test server runs on SQLite, which has no backups; scripts/image_check.sh makes real ones
  await page.route("**/api/backups", (route) =>
    route.fulfill({
      json: {
        on: true,
        late: false,
        busy: false,
        failed_at: null,
        backups: [0, 1, 2].map((n) => ({
          at: new Date(Date.UTC(2026, 2, 12 - n, 23, 30)).toISOString(),
          size: 18_400_000 - n * 120_000,
        })),
      },
    }),
  );
  await page.reload();
  await expect(page.getByText("Güncel", { exact: true }).last()).toBeVisible();
  await expect(page.getByText("13.03.2026 02:30")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/system-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/system-light.png` });
});

test("the regulator's numbers, one added and taken back", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/settings?tab=parameters");
  await expect(page.getByRole("cell", { name: "7.500,00 TL/MWh" })).toBeVisible();
  await page.getByRole("button", { name: "Değer ekle" }).click();
  const drawer = page.getByRole("dialog");
  await drawer.getByLabel(/^Başlangıç/).fill("2030-01-01");
  await drawer.getByLabel(/^Değer/).fill("9000");
  await drawer.getByLabel(/^Kaynak/).fill("Karar 1");
  await page.screenshot({ path: `${SHOTS}/parameters-form.png` });
  await drawer.getByRole("button", { name: "Kaydet" }).click();
  await expect(drawer).toBeHidden();
  await expect(page.getByRole("cell", { name: "9.000,00 TL/MWh" })).toBeVisible();
  await page.getByRole("button", { name: "Kapat" }).click();
  await page.screenshot({ path: `${SHOTS}/parameters-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/parameters-light.png` });
  await page.getByRole("button", { name: "Değeri kaldır" }).click();
  await expect(page.getByRole("cell", { name: "9.000,00 TL/MWh" })).toHaveCount(0);
});
