// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

const READER = { email: "forecast@example.com", password: "demo-only-password" };

test("the imbalance of yesterday and of the month", async ({ page }) => {
  await page.request.post("/api/login", { data: READER });
  await page.goto("/");
  const card = page.getByRole("link", { name: /MWh, ölçülenin %/ }).first();
  await expect(card).toBeVisible();
  await page.setViewportSize({ width: 1440, height: 1500 });
  await card.click();
  await expect(page).toHaveURL(/imbalance\?day=/);
  await expect(page.getByRole("heading", { name: "Dengesizlik", exact: true })).toBeVisible();
  const day = page.getByRole("table").last();
  await expect(day).toContainText("Kendi okumanız");
  await expect(page.locator("canvas").first()).toBeVisible();
  await page.waitForTimeout(500); // the chart draws itself
  await page.screenshot({ path: `${SHOTS}/imbalance-dark.png` });
  await expect(page.getByRole("columnheader", { name: "Maliyet (TRY)" }).first()).toBeInViewport({ ratio: 1 });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${SHOTS}/imbalance-light.png` });
});
