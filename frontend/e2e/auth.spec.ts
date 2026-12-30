// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, test } from "@playwright/test";
import { DEMO, SHOTS } from "./fixtures";

test("sign in, see the users, sign out", async ({ page }) => {
  await page.goto("/settings?tab=users");
  await page.getByLabel("E-posta").fill(DEMO.email);
  await page.getByLabel("Parola").fill("wrong");
  await page.getByRole("button", { name: "Oturum aç" }).click();
  await expect(page.getByRole("alert")).toHaveText("E-posta ya da parola yanlış.");
  await page.screenshot({ path: `${SHOTS}/login.png` });

  await page.getByLabel("Parola").fill(DEMO.password);
  await page.getByRole("button", { name: "Oturum aç" }).click();
  await expect(page.getByRole("cell", { name: DEMO.email })).toBeVisible();
  await expect(page.getByText("Demo Enerji")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/settings-users.png` });

  await page.getByRole("button", { name: "Kullanıcı menüsü" }).click();
  await page.getByRole("button", { name: "Oturumu kapat" }).click();
  await expect(page.getByLabel("E-posta")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("E-posta")).toBeVisible();
});
