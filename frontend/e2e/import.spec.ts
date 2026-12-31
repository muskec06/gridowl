// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { execFileSync } from "node:child_process";
import { mkdtempSync, readdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, SHOTS, test } from "./fixtures";

test("drop workbooks, preview, store, import again", async ({ page }) => {
  const folder = mkdtempSync(join(tmpdir(), "gridowl-import-"));
  execFileSync("uv", ["run", "--no-sync", "python", "-m", "sim.demo", folder, "1"], {
    cwd: "../backend",
    env: { ...process.env, PYTHONPATH: ".." },
  });
  writeFileSync(join(folder, "liste.xlsx"), "x");
  const files = readdirSync(folder).map((name) => join(folder, name));
  const open = async () => {
    await page.getByRole("button", { name: "Excel içe aktar" }).click();
    const drawer = page.getByRole("dialog");
    await drawer.locator("input[type=file]").setInputFiles(files);
    await expect(drawer.getByRole("row")).toHaveCount(7);
    return drawer;
  };

  await page.goto("/meters");
  const first = await open();
  await expect(first.getByText("Okunabilir bir Excel dosyası değil")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/import-dark.png` });
  await first.getByRole("button", { name: "Kaydet" }).click();
  await expect(page.getByText(/saat kaydedildi/)).toBeVisible();

  const second = await open();
  await expect(second.getByText("Değişiklik yok")).toHaveCount(5);
  await expect(second.getByRole("button", { name: "Kaydet" })).toBeDisabled();

  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Son 30 gün" }).click();
  await expect(page.getByRole("img", { name: "Tüketim, MWh" })).toBeVisible();
  await expect(page.getByRole("table", { name: "Gün gün gelen okumalar" })).toBeVisible();
  for (const theme of ["dark", "light"]) {
    await page.evaluate((value) => localStorage.setItem("gridowl.theme", value), theme);
    await page.reload();
    await expect(page.locator("canvas").first()).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/portfolio-${theme}.png` });
  }
});

/** Two days in quarters, as some portal could write them; one quarter of the second day lacks. */
const PORTAL_FILE = `
import sys
from datetime import datetime, timedelta
from openpyxl import Workbook
book = Workbook()
page = book.active
page.append(["Saatlik olmayan rapor"])
page.append(["An", "RI", "AI", "AE"])
start = datetime(2026, 11, 3)
for quarter in range(1, 193):
    if quarter != 150:
        at = start + timedelta(minutes=15 * quarter)
        page.append([at.strftime("%d.%m.%Y %H:%M"), 1, 2.5, 0])
book.save(sys.argv[1])
`;

test("describe the workbook of a portal nobody knows", async ({ page }) => {
  const file = join(mkdtempSync(join(tmpdir(), "gridowl-layout-")), "rapor.xlsx");
  execFileSync("uv", ["run", "--no-sync", "python", "-c", PORTAL_FILE, file], { cwd: "../backend" });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/meters");
  await page.getByRole("button", { name: "Excel içe aktar" }).click();
  const drawer = page.getByRole("dialog");
  await drawer.locator("input[type=file]").setInputFiles(file);
  await expect(drawer.getByText("Düzeni henüz tanımlı değil")).toBeVisible();
  await drawer.getByRole("button", { name: "Tanıt" }).click();

  // no usual word stands in the headings, so nothing is guessed
  await expect(drawer.getByText(/Eksik var/)).toBeVisible();
  await drawer.getByRole("radio", { name: "Başlıklar 2. satırda" }).check();
  await drawer.getByLabel("1. sütun").selectOption("Saat");
  await drawer.getByLabel("3. sütun").selectOption("Tüketim");
  await expect(drawer.getByText(/Saat geçerli değil \(satır 3\)/)).toBeVisible();
  await expect(drawer.getByRole("button", { name: "Düzeni kaydet" })).toBeDisabled();
  await drawer.getByLabel("Bir satır").selectOption("15 dakika");
  await drawer.getByLabel("Yazılan saat").selectOption("dönemin sonu");
  await expect(drawer.getByText("03.11.2026 – 04.11.2026")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/layout-dark.png` });
  await page.evaluate(() => document.documentElement.setAttribute("data-theme", "light"));
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/layout-light.png` });
  await drawer.getByLabel(/Düzenin adı/).fill("Demo portal");
  await drawer.getByRole("button", { name: "Düzeni kaydet" }).click();

  const choice = drawer.getByLabel("Hangi sayaç? rapor.xlsx");
  await choice.selectOption({ index: 1 });
  await expect(drawer.getByText("kaydedilecek 47 saat")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/layout-known-light.png` });
  await drawer.getByRole("button", { name: "Demo portal düzenini sil" }).click();
  await expect(drawer.getByText("Tanımlı düzenler")).toHaveCount(0);
});
