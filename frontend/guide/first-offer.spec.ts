// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { readdirSync } from "node:fs";
import { join } from "node:path";
import { expect, type Page, test } from "@playwright/test";

const { GUIDE_TOKEN = "", GUIDE_BOOKS = "" } = process.env;

/** Follows the first open line of "Until the first offer" and fills in the form it leads to. */
async function add(page: Page, line: string, button: string, values: Record<string, string>) {
  await page.getByRole("link", { name: "Bugün", exact: true }).click();
  await page.getByRole("link", { name: line, exact: true }).click();
  await page.getByRole("button", { name: button }).first().click();
  const form = page.getByRole("dialog");
  for (const [label, value] of Object.entries(values)) {
    const field = form.getByLabel(new RegExp(`^${label}( \\*)?$`));
    if ((await field.evaluate((element) => element.tagName)) === "SELECT") {
      await field.selectOption({ label: value });
    } else await field.fill(value);
  }
  await form.getByRole("button", { name: /^(Kaydet|Ekle)$/ }).click();
  await expect(form).toHaveCount(0);
}

test("from the link to the first offer file, as section 5 and 6 of the guide say", async ({ page }) => {
  await page.goto(`/welcome#${GUIDE_TOKEN}`);
  await page.getByLabel("Yeni parola", { exact: true }).fill("a sentence of my own");
  await page.getByLabel("Yeni parola (tekrar)").fill("a sentence of my own");
  await page.getByRole("button", { name: "Kaydet ve oturum aç" }).click();
  await expect(page.getByRole("heading", { name: "İlk teklife kadar" })).toBeVisible();

  await add(page, "Şirket", "Şirket ekle", { Ad: "My Supply", "Piyasa rolü": "Perakende tedarikçi" });
  await add(page, "Uzlaştırma birimi", "Uzlaştırma birimi ekle", {
    Ad: "My Portfolio",
    Yön: "Tüketim",
    "Lisans sahibi": "My Supply",
  });
  await add(page, "Tesis", "Tesis ekle", { Ad: "Site", Enlem: "39", Boylam: "35" });
  const books = readdirSync(GUIDE_BOOKS);
  const portalId = books[0]!.replace(/^.*_/, "").replace(".xlsx", "");
  await add(page, "Uzlaştırma birimine bağlı sayaç", "Sayaç ekle", {
    Ad: "My meter",
    "Portal numarası": portalId,
    Yön: "Tüketim",
    Kaynak: "Excel dosyası",
    Tesis: "Site",
    "Uzlaştırma birimi": "My Portfolio",
  });

  await page.getByRole("link", { name: "Bugün", exact: true }).click();
  await page.getByRole("link", { name: "Sayaç verisi", exact: true }).click();
  await page.getByRole("button", { name: "Excel içe aktar" }).click();
  const files = books.filter((name) => name.includes(portalId));
  const drawer = page.getByRole("dialog");
  await drawer.locator("input[type=file]").setInputFiles(files.map((f) => join(GUIDE_BOOKS, f)));
  await drawer.getByRole("button", { name: "Kaydet" }).click();
  await expect(page.getByText(/saat kaydedildi/)).toBeVisible();

  await page.getByRole("link", { name: "Bugün", exact: true }).click();
  await page.getByRole("link", { name: "Tahmin", exact: true }).last().click();
  await page.getByRole("button", { name: /üret$/i }).click();
  await expect(page.getByRole("img", { name: "Tahmin, MWh" })).toBeVisible();

  await page.getByRole("link", { name: "Bugün", exact: true }).click();
  await page.getByRole("link", { name: "Onaylı teklif", exact: true }).click();
  await page.getByRole("button", { name: "Tahminden oluştur" }).click();
  await page.getByLabel("En düşük fiyat").fill("0");
  await page.getByLabel("En yüksek fiyat").fill("100");
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByRole("button", { name: "Onayla" }).click();
  await expect(page.getByText("Teklif onaylandı")).toBeVisible();
  const saved = page.waitForEvent("download");
  await page.getByRole("button", { name: "Saatlik teklif (Excel)" }).click();
  expect((await saved).suggestedFilename()).toMatch(/^GOP_.*_v1\.xlsx$/);
  await page.getByRole("link", { name: "Bugün", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Bugün" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "İlk teklife kadar" })).toHaveCount(0);
});
