// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, test } from "@playwright/test";

const SHOTS = "../out/screenshots";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/health", (route) =>
    route.fulfill({ json: { status: "ok", version: "9.9.9" } }),
  );
});

for (const theme of ["dark", "light"] as const) {
  test(`shell renders in the ${theme} theme`, async ({ page }) => {
    await page.addInitScript((value) => localStorage.setItem("gridowl.theme", value), theme);
    await page.goto("/");
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    await expect(page.getByRole("heading", { level: 1, name: "Bugün" })).toBeVisible();
    await page.getByRole("button", { name: "Kullanıcı menüsü" }).click();
    await expect(page.getByText("Sürüm 9.9.9")).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/shell-${theme}.png` });
    await page.keyboard.press("Escape");
    await expect(page.getByText("Sürüm 9.9.9")).toBeHidden();
  });
}

test("the delivery day stays in the address while navigating", async ({ page }) => {
  await page.goto("/?day=2027-01-15");
  await page.getByRole("link", { name: "Tahmin" }).click();
  await expect(page).toHaveURL("/forecast?day=2027-01-15");
  await expect(page.getByText("15 Ocak 2027 Cuma")).toBeVisible();
  await page.getByRole("button", { name: "Switch to English" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Forecast" })).toBeVisible();
});

test("an unknown address leads back to Today", async ({ page }) => {
  await page.goto("/nowhere");
  await page.getByRole("link", { name: "Bugün sayfasına git" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Bugün" })).toBeVisible();
});
