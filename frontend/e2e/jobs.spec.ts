// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("run a job now, read its log, backfill, change the schedule", async ({ page }) => {
  await page.goto("/jobs");
  const jobs = page.getByRole("table").first();
  const sync = jobs.getByRole("row", { name: /Sayaç okumalarını al/ });
  await sync.getByRole("button", { name: "Şimdi çalıştır" }).click();
  await expect(sync.getByText("Tamam")).toBeVisible({ timeout: 15_000 });
  const runs = page.getByRole("table").last();
  await expect(runs.getByText(/Sayaç: 2 · Yeni saat: \d+/).first()).toBeVisible();

  await sync.getByRole("button", { name: "Geçmişi doldur" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Başlat" }).click();
  await expect(page.getByText("7 çalışma sıraya alındı")).toBeVisible();
  await expect(runs.getByText("Geçmişi doldur")).toHaveCount(7);
  await page.screenshot({ path: `${SHOTS}/jobs-dark.png` });

  await page.getByRole("button", { name: "Kapat" }).click(); // the message lies over the last rows
  await runs.getByRole("button", { name: "Günlük" }).last().click();
  await expect(page.getByRole("dialog").locator("pre")).toContainText("Demo River Plant meter");
  await page.keyboard.press("Escape");

  await sync.getByRole("button", { name: "Düzenle" }).click();
  const form = page.getByRole("dialog");
  await form.getByLabel("Çalışma saatleri").fill("sabah");
  await form.getByRole("button", { name: "Kaydet" }).click();
  await expect(form.getByText(/06:30, 09:15 ya da/)).toBeVisible();
  await form.getByLabel("Çalışma saatleri").fill("06:30, 09:15");
  await form.getByRole("button", { name: "Kaydet" }).click();
  await expect(sync.getByText("06:30, 09:15")).toBeVisible();
});
