// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("change a day of the calendar and put it back", async ({ page }) => {
  await page.goto("/settings?tab=holidays");
  await page.getByRole("button", { name: "Sonraki yıl" }).click();
  while (!(await page.getByText("2027", { exact: true }).isVisible())) {
    await page.getByRole("button", { name: "Önceki yıl" }).click();
  }
  const row = page.getByRole("row", { name: /29 Ekim 2027/ });
  await expect(row).toContainText("Cumhuriyet Bayramı");
  await row.getByRole("button", { name: "Düzenle" }).click();
  await page.getByRole("dialog").getByLabel("Gün türü").selectOption("normal");
  await page.getByRole("dialog").getByRole("button", { name: "Kaydet" }).click();
  await expect(row).toContainText("Değiştirildi");
  await page.screenshot({ path: `${SHOTS}/holidays-dark.png` });
  await row.getByRole("button", { name: "Yerleşik takvime dön" }).click();
  await expect(row).toContainText("Cumhuriyet Bayramı");
  await page.getByRole("button", { name: "Sonraki yıl" }).click();
  await expect(page.getByText(/2028 yılının dini bayramları/)).toBeVisible();
});
