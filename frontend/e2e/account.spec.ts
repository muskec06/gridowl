// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { DEMO, expect, SHOTS, test } from "./fixtures";

test("the audit log, and a password that is refused", async ({ page }) => {
  const problems: string[] = [];
  page.on("console", (message) => {
    if (message.text().includes("Content Security Policy")) problems.push(message.text());
  });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/settings?tab=audit");
  await expect(page.getByRole("button", { name: "Oturum açıldı" }).first()).toBeVisible();
  await page.getByLabel("Bütün kayıtlar").selectOption({ label: "Santral" });
  const added = page.getByRole("button", { name: "Eklendi" }).first();
  await expect(added).toBeVisible();
  await expect(page.getByRole("button", { name: "Oturum açıldı" })).toHaveCount(0);
  await page.screenshot({ path: `${SHOTS}/audit-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await added.click();
  await expect(page.getByRole("dialog").getByText("installed_mw")).toBeVisible();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/audit-light.png` });
  await page.getByRole("dialog").getByRole("button", { name: "Kapat" }).click();

  await page.getByRole("button", { name: "Kullanıcı menüsü", exact: true }).click();
  await page.getByRole("button", { name: "Parola ve oturumlar" }).click();
  const panel = page.getByRole("dialog");
  await panel.getByLabel("Şimdiki parola").fill("not the password");
  await panel.getByLabel(/^Yeni parola(?! \(tekrar)/).fill("a long new password");
  await panel.getByLabel("Yeni parola (tekrar)").fill("another long password");
  await panel.getByRole("button", { name: "Parolayı değiştir" }).click();
  await expect(panel.getByText("İkisi aynı değil.")).toBeVisible();
  await panel.getByLabel("Yeni parola (tekrar)").fill("a long new password");
  await panel.getByRole("button", { name: "Parolayı değiştir" }).click();
  await expect(panel.getByText("Şimdiki parolanız bu değil.")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/account-light.png` });
  // the charts live with the rules for what a page may load
  await page.request.post("/api/login", { data: { ...DEMO, email: "forecast@example.com" } });
  const day = new Date(Date.now() - 2 * 86_400_000).toISOString().slice(0, 10);
  await page.goto(`/market?day=${day}`);
  await expect(page.locator("canvas").first()).toBeVisible();
  expect(problems).toEqual([]);
});
