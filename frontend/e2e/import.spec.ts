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
  await expect(first.getByText("Dosya adı tanınmadı")).toBeVisible();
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
