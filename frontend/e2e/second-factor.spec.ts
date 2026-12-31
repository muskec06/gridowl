// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { createHmac } from "node:crypto";
import { DEMO, expect, SHOTS, test } from "./fixtures";

const LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";

/** What the app on the phone shows, some 30-second steps from now. */
function codeOf(secret: string, ahead = 0): string {
  const bits = [...secret].map((c) => LETTERS.indexOf(c).toString(2).padStart(5, "0")).join("");
  const key = Buffer.from(bits.match(/.{8}/g)!.map((byte) => parseInt(byte, 2)));
  const step = Buffer.alloc(8);
  step.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000) + ahead));
  const digest = createHmac("sha1", key).update(step).digest();
  const at = digest[19]! & 15;
  return String((digest.readUInt32BE(at) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

test("a person sets up the second factor and signs in with it", async ({ page }) => {
  const person = { email: "phone@example.com", password: "a password of my own" };
  const invited = await page.request.post("/api/users", {
    data: { email: person.email, name: "Phone person", role: "viewer" },
  });
  const { token } = await invited.json();
  await page.request.post("/api/welcome", { data: { token, password: person.password } });
  await page.request.post("/api/login", { data: person });

  // the organization requires it: nothing else opens. Only this answer is made here, because
  // the rule would lock out the other tests
  await page.route("**/api/me", async (route) => {
    const answer = await route.fetch();
    const me = await answer.json();
    await route.fulfill({ json: { ...me, second_factor_needed: !me.second_factor } });
  });
  await page.goto("/offers");
  await expect(page.getByText("Şirketiniz ikinci doğrulamayı zorunlu tutuyor.")).toBeVisible();
  await page.getByLabel("Şimdiki parola").fill(person.password);
  await page.getByRole("button", { name: "Devam et" }).click();
  await expect(page.getByRole("img", { name: /karekod/ })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/second-factor-dark.png` });
  const address = await page.getByRole("link", { name: /uygulamada aç/ }).getAttribute("href");
  const secret = new URL(address!).searchParams.get("secret")!;
  await page.getByLabel(/şimdi gösterdiği kod/).fill("000 000");
  await page.getByRole("button", { name: "Onayla" }).click();
  await expect(page.getByRole("alert")).toContainText("Kod yanlış");
  await page.getByLabel(/şimdi gösterdiği kod/).fill(codeOf(secret));
  await page.getByRole("button", { name: "Onayla" }).click();
  await expect(page.getByRole("heading", { name: "Kurtarma kodları" })).toBeVisible();
  const recovery = await page.locator("ul.font-mono li").first().innerText();
  await page.getByRole("button", { name: "Sakladım" }).click();
  await expect(page.getByRole("heading", { name: "Teklifler" })).toBeVisible();

  await page.getByRole("button", { name: "Kullanıcı menüsü", exact: true }).click();
  await page.getByRole("button", { name: "Hesap ve oturum" }).click();
  await expect(page.getByRole("dialog").getByText("10 kurtarma kodu kaldı.")).toBeVisible();
  await page.unroute("**/api/me");
  await page.request.post("/api/logout");
  await page.goto("/");
  await page.getByRole("button", { name: "Oturum aç" }).waitFor();
  await page.getByLabel("E-posta").fill(person.email);
  await page.getByLabel("Parola").fill(person.password);
  await page.getByRole("button", { name: "Oturum aç" }).click();
  await expect(page.getByLabel("Uygulamadaki kod")).toBeFocused();
  await page.screenshot({ path: `${SHOTS}/login-code-dark.png` });
  await page.getByLabel("Uygulamadaki kod").fill(recovery);
  await page.getByRole("button", { name: "Oturum aç" }).click();
  await expect(page.getByRole("heading", { name: "Bugün" })).toBeVisible();

  // the phone is lost
  await page.request.post("/api/login", { data: DEMO });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/settings?tab=users");
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await expect(page.getByLabel("Hazırlayan onaylamaz")).not.toBeChecked();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/people-rules-light.png` });
  await page.getByLabel("İkinci doğrulama herkes için zorunlu").click();
  await expect(page.getByText("Önce kendi ikinci doğrulamanızı açın.")).toBeVisible();
  const row = page.getByRole("row", { name: /phone@example.com/ });
  await row.getByRole("button", { name: /Telefon kayıp/ }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Kapat", exact: true }).last().click();
  await expect(page.getByText("İkinci doğrulama kapatıldı")).toBeVisible();
  const again = await page.request.post("/api/login", { data: person });
  expect(again.status()).toBe(200);
});
