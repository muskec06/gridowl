// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { execFileSync } from "node:child_process";
import { mkdtempSync, readdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import type { Page } from "@playwright/test";
import { expect, SHOTS, test } from "./fixtures";

const LATE = "90000003"; // the meter whose files come later

const step = (page: Page, name: string) => page.getByRole("listitem").filter({ hasText: name });
const menu = (page: Page, name: string) =>
  page.getByRole("navigation").getByRole("link", { name, exact: true }).click();

async function bringFiles(page: Page, files: string[]) {
  await page.getByRole("button", { name: "Excel içe aktar" }).click();
  const drawer = page.getByRole("dialog");
  await drawer.locator("input[type=file]").setInputFiles(files);
  await drawer.getByRole("button", { name: "Kaydet" }).click();
  await expect(drawer).toBeHidden();
}

async function runJob(page: Page, name: RegExp) {
  await menu(page, "Görevler");
  const row = page.getByRole("table").first().getByRole("row", { name });
  await row.getByRole("button", { name: "Şimdi çalıştır" }).click();
  await expect(row.getByText("Tamam")).toBeVisible({ timeout: 20_000 });
}

/** One day of a supplier's work, by clicking only: no address is typed after the start. */
test("from meter data to the export file without leaving the app", async ({ page }) => {
  test.setTimeout(90_000);
  const folder = mkdtempSync(join(tmpdir(), "gridowl-loop-"));
  execFileSync("uv", ["run", "--no-sync", "python", "-m", "sim.demo", folder, "2"], {
    cwd: "../backend",
    env: { ...process.env, PYTHONPATH: ".." },
  });
  const files = readdirSync(folder).map((name) => join(folder, name));
  const login = { email: "loop@example.com", password: "demo-only-password" };
  await page.request.post("/api/login", { data: login });
  await page.goto("/");
  const began = Date.now();
  await expect(step(page, "Okumalar tamam")).toContainText(/saatinde okuma yok/);

  await test.step("import: one meter is still missing", async () => {
    await page.getByRole("link", { name: "Okumalar tamam" }).click();
    await bringFiles(
      page,
      files.filter((file) => !file.includes(LATE)),
    );
  });
  await test.step("fill the missing hours", () => runJob(page, /Geciken saatleri doldur/));
  await test.step("forecast", async () => {
    await menu(page, "Bugün");
    await page.getByRole("link", { name: "Tahmin üretildi" }).click();
    await page.getByRole("button", { name: /üret$/i }).click();
    await expect(page.getByRole("img", { name: "Tahmin, MWh" })).toBeVisible();
  });
  await test.step("offer: make, correct, look elsewhere, save, approve", async () => {
    await menu(page, "Bugün");
    await page.getByRole("link", { name: "Teklif hazırlandı" }).click();
    await page.getByRole("button", { name: "Tahminden oluştur" }).click();
    await page.getByLabel("En düşük fiyat").fill("0");
    await page.getByLabel("En yüksek fiyat").fill("100");
    const hour = page.getByLabel("Lot 03:00–04:00");
    const corrected = String(Number(await hour.inputValue()) + 1);
    await hour.fill(corrected);
    await menu(page, "Tahmin");
    await expect(page.getByRole("img", { name: "Tahmin, MWh" })).toBeVisible();
    await menu(page, "Teklifler");
    await expect(hour).toHaveValue(corrected); // typed, not saved, and still there
    await page.getByRole("button", { name: "Kaydet" }).click();
    await page.getByRole("button", { name: "Onayla" }).click();
    await expect(page.getByText("Teklif onaylandı")).toBeVisible();
  });
  await test.step("export", async () => {
    const saved = page.waitForEvent("download");
    await page.getByRole("button", { name: "Saatlik teklif (Excel)" }).click();
    expect((await saved).suggestedFilename()).toMatch(/^GOP_.*_v1\.xlsx$/);
    const schedule = page.waitForEvent("download");
    await page.getByRole("button", { name: "KGÜP (CSV)" }).click();
    expect((await schedule).suggestedFilename()).toMatch(/^KGUP_.*_v1\.csv$/);
  });
  await test.step("the late files arrive and replace what was filled in", async () => {
    await menu(page, "Bugün");
    await expect(page.getByText("5 / 6")).toBeVisible();
    await page.getByRole("link", { name: "Okumalar tamam" }).click();
    await bringFiles(
      page,
      files.filter((file) => file.includes(LATE)),
    );
  });
  await test.step("Today shows the day as done", async () => {
    await menu(page, "Bugün");
    await expect(page.getByText("6 / 6")).toBeVisible();
    await expect(page.getByRole("listitem").getByText("Tamam", { exact: true })).toHaveCount(6);
  });
  const seconds = Math.round((Date.now() - began) / 1000);
  test.info().annotations.push({ type: "loop", description: `walked in ${seconds} s` });
  writeFileSync(`${SHOTS}/loop-seconds.txt`, String(seconds));
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.screenshot({ path: `${SHOTS}/loop-done.png` });
});
