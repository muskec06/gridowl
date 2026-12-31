// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("invite a person, who chooses a password and sees the first steps", async ({
  page,
  browser,
  baseURL,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/settings?tab=users");
  await page.getByRole("button", { name: "Kişi davet et" }).click();
  const email = `guest-${Date.now()}@example.com`;
  const form = page.getByRole("dialog");
  await form.getByLabel(/^Ad/).first().fill("Demo guest");
  await form.getByLabel("E-posta").fill(email);
  await form.getByRole("button", { name: "Kişi davet et" }).click();
  const link = await page.getByRole("textbox", { name: "Parola bağlantısı" }).inputValue();
  expect(link).toContain("/welcome#");
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/people-dark.png` });

  const guest = await browser.newContext({ baseURL, storageState: undefined, locale: "tr-TR" });
  const own = await guest.newPage();
  await own.setViewportSize({ width: 1440, height: 1000 });
  await own.goto(link);
  await own.getByLabel("Yeni parola", { exact: true }).fill("a guest's own password");
  await own.getByLabel("Yeni parola (tekrar)").fill("a guest's own password");
  await own.screenshot({ path: `${SHOTS}/welcome-dark.png` });
  // an empty organization; the demo one has its first offer
  await own.route("**/api/first-steps", (route) =>
    route.fulfill({
      json: ["party", "unit", "site", "meter", "readings", "forecast", "offer"].map(
        (step, n) => ({ step, done: n < 3 }),
      ),
    }),
  );
  await own.getByRole("button", { name: "Kaydet ve oturum aç" }).click();
  await expect(own.getByRole("heading", { name: "İlk teklife kadar" })).toBeVisible();
  await own.getByRole("button", { name: "Küçült" }).click();
  await own.reload(); // stays folded
  await expect(own.getByRole("button", { name: "Tüm adımları göster" })).toBeVisible();
  await expect(own.getByRole("heading", { name: "İlk teklife kadar" })).toBeVisible();
  await expect(own.getByRole("button", { name: "Küçült" })).toBeHidden();
  await own.getByRole("button", { name: "Tüm adımları göster" }).click();
  expect(own.url()).not.toContain("welcome");
  await own.waitForTimeout(500);
  await own.screenshot({ path: `${SHOTS}/first-steps-dark.png` });
  await own.getByRole("button", { name: "Açık temaya geç" }).click();
  await own.screenshot({ path: `${SHOTS}/first-steps-light.png` });

  // the link works once
  await own.goto("/settings");
  await own.goto(link);
  await own.getByLabel("Yeni parola", { exact: true }).fill("a guest's own password");
  await own.getByLabel("Yeni parola (tekrar)").fill("a guest's own password");
  await own.getByRole("button", { name: "Kaydet ve oturum aç" }).click();
  await expect(own.getByRole("alert")).toContainText("Bu bağlantı kullanılmış");
  await guest.close();
});
