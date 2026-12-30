// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("add a portal, test it, fetch a plant's readings", async ({ page }) => {
  await page.goto("/settings?tab=connections");
  await page.getByRole("button", { name: "Bağlantı ekle" }).click();
  const form = page.getByRole("dialog");
  await form.getByLabel("Ad", { exact: false }).first().fill("Yeni portal");
  await form.getByLabel("Adres").fill("http://example.com");
  await form.getByLabel("Kullanıcı adı").fill("demo");
  await form.getByLabel("Parola").fill("yanlış");
  await form.getByRole("button", { name: "Kaydet" }).click();
  await expect(form.getByText("Bu kurulumda bu adrese çağrı yapılamaz.")).toBeVisible();
  await form.getByLabel("Adres").fill("http://127.0.0.1:4174/portal-a");
  await form.getByRole("button", { name: "Kaydet" }).click();
  await expect(form).toBeHidden();

  await page.getByRole("row", { name: /Yeni portal/ }).getByRole("button", { name: "Dene" }).click();
  await expect(page.getByText("Yeni portal: Kullanıcı adı ya da parola kabul edilmedi.")).toBeVisible();
  await page
    .getByRole("row", { name: /Demo Portal B/ })
    .getByRole("button", { name: "Dene" })
    .click();
  await expect(page.getByText("Demo Portal B çalışıyor: 2 sayaç bulundu")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/connections-dark.png` });

  // the market: only the sign-in is tried
  await page.getByRole("button", { name: "Bağlantı ekle" }).click();
  await form.getByLabel("Ad", { exact: false }).first().fill("Demo GÖP");
  await form.getByLabel("Sistem").selectOption("EPİAŞ Gün Öncesi Piyasası (GÖP)");
  await form.getByLabel("Adres").fill("http://127.0.0.1:4174/gop-servis/rest");
  await form.getByLabel("Kullanıcı adı").fill("demo");
  await form.getByLabel("Parola").fill("demo");
  await form.getByRole("button", { name: "Kaydet" }).click();
  await expect(form).toBeHidden();
  await page.getByRole("row", { name: /Demo GÖP/ }).getByRole("button", { name: "Dene" }).click();
  await expect(page.getByText("Demo GÖP: EPİAŞ girişi yapıldı, hiçbir şey gönderilmedi")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/connections-gop-dark.png` });

  await page.goto("/meters");
  await page.getByRole("table").last().getByRole("link", { name: "Demo Solar Plant meter" }).click();
  await page.getByRole("button", { name: "Son 7 günü al" }).click();
  await expect(page.getByText(/saat kaydedildi/)).toBeVisible();
});
