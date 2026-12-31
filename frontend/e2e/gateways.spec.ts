// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

const READER = { email: "forecast@example.com", password: "demo-only-password" };

test("a device is added, sends with its key, and its value gets a meaning", async ({ page }) => {
  await page.request.post("/api/login", { data: READER });
  await page.setViewportSize({ width: 1440, height: 1500 });
  await page.goto("/settings?tab=gateways");
  await expect(page.getByRole("heading", { name: "Demo Gateway" })).toBeVisible();
  await expect(page.getByText("Aktif enerji, çekiş").first()).toBeVisible();

  await page.getByRole("button", { name: "Cihaz ekle" }).click();
  const drawer = page.getByRole("dialog");
  const name = `Kutu ${Date.now()}`;
  await drawer.getByLabel("Cihazın adı").fill(name);
  await drawer.getByLabel("Tesis").selectOption({ index: 1 });
  await drawer.getByRole("button", { name: "Kaydet" }).click();
  const key = await drawer.getByLabel("Cihaz anahtarı", { exact: true }).last().inputValue();
  expect(key).toMatch(/^gwf_.{40,}/);
  await page.screenshot({ path: `${SHOTS}/gateway-key.png` });
  await page.keyboard.press("Escape");
  await expect(page.getByText("Hiç bağlanmadı")).toBeVisible();

  const now = new Date();
  const sent = await page.request.post("/api/field/v1/readings", {
    headers: { Authorization: `Bearer ${key}` },
    data: { sent_at: now, readings: [{ at: now, values: { "a.kwh": 1234.5 } }] },
  });
  expect(await sent.json()).toMatchObject({ stored: 1, known: 0 });
  await page.reload();
  await page.getByRole("button", { name: "Tanımla: a.kwh" }).click();
  await drawer.getByLabel("Ne ölçüyor").selectOption("energy_out");
  await drawer.getByLabel("Sayaç ya da santral").selectOption({ index: 1 });
  await drawer.getByLabel("Çarpan").fill("40");
  await page.screenshot({ path: `${SHOTS}/gateway-channel.png` });
  await drawer.getByRole("button", { name: "Kaydet" }).click();
  await expect(page.getByText("49.380,00 kWh")).toBeVisible();
  await page.getByRole("button", { name: "Kapat" }).click();
  await expect(page.getByRole("heading", { name: "OSOS ile karşılaştırma" })).toBeVisible();
  await expect(page.getByText("Uyumlu").first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/gateways-dark.png`, fullPage: true });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/gateways-light.png`, fullPage: true });

  await page.getByRole("button", { name: `Anahtarı iptal et: ${name}` }).click();
  await drawer.getByRole("button", { name: "Anahtarı iptal et" }).click();
  await expect(page.getByText("Anahtar iptal edildi")).toBeVisible();
});
