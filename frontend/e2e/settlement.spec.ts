// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

const READER = { email: "forecast@example.com", password: "demo-only-password" };

test("a settled month stands beside the own readings", async ({ page }) => {
  await page.request.post("/api/login", { data: READER });
  await page.goto("/settlement");
  await expect(page.getByText("Henüz uzlaştırma yok")).toBeVisible();

  // the month before last was published for sure
  const now = new Date(Date.now() + 3 * 3_600_000);
  const month = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 2, 15));
  const day = month.toISOString().slice(0, 10);
  const jobs = await (await page.request.get("/api/jobs")).json();
  const job = jobs.find((row: { kind: string }) => row.kind === "settlement-data");
  const asked = await page.request.post(`/api/jobs/${job.id}/run`, {
    data: { first: day, last: day },
  });
  expect(asked.ok()).toBe(true);
  await expect
    .poll(async () => (await (await page.request.get("/api/settlement/months")).json()).months.length, {
      timeout: 30_000,
    })
    .toBe(1);

  await page.setViewportSize({ width: 1440, height: 1300 });
  await page.reload();
  const row = page.getByRole("row", { name: /Demo Hypermarket/ });
  await expect(row).toContainText("Farklı");
  await expect(row).toContainText("120"); // five days
  await row.getByRole("button").click();
  await expect(page).toHaveURL(/meter=\d+/);
  await expect(page.getByRole("heading", { name: "Demo Hypermarket" })).toBeVisible();
  await expect(page.locator("canvas").first()).toBeVisible();
  await page.waitForTimeout(500); // the chart draws itself
  await page.screenshot({ path: `${SHOTS}/settlement-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${SHOTS}/settlement-light.png` });
});

test("a month in one page and one file", async ({ page }) => {
  await page.request.post("/api/login", { data: READER });
  // the test above fetched its settlement
  const now = new Date(Date.now() + 3 * 3_600_000);
  const month = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 2, 1));
  const period = month.toISOString().slice(0, 10);
  await page.setViewportSize({ width: 1440, height: 1200 });
  await page.goto(`/report?month=${period}`);
  await expect(page.getByRole("heading", { name: "Aylık rapor" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "Demo Portfolio" })).toBeVisible();
  await expect(page.getByText("Fark neden oluştu?")).toBeVisible();

  const saved = page.waitForEvent("download");
  await page.getByRole("button", { name: "Excel" }).click();
  expect((await saved).suggestedFilename()).toBe(`rapor_${period.slice(0, 7)}_Demo-Supply.xlsx`);
  await page.screenshot({ path: `${SHOTS}/report-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/report-light.png` });

  await page.getByLabel("Uzlaştırma ayı").selectOption({ index: 0 });
  await expect(page.getByText("Uzlaştırma daha yayımlanmadı")).toBeVisible();
});

test("invoices and collateral", async ({ page }) => {
  await page.request.post("/api/login", { data: READER });
  const jobs = await (await page.request.get("/api/jobs")).json();
  const job = jobs.find((row: { kind: string }) => row.kind === "payments");
  // the invoice of the month before last was issued last month and is paid
  const now = new Date(Date.now() + 3 * 3_600_000);
  const day = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 1, 15))
    .toISOString()
    .slice(0, 10);
  const asked = await page.request.post(`/api/jobs/${job.id}/run`, {
    data: { first: day, last: day },
  });
  expect(asked.ok()).toBe(true);
  await page.setViewportSize({ width: 1440, height: 1000 });
  await expect
    .poll(async () => (await (await page.request.get("/api/settlement/payments")).json()).collateral.length, {
      timeout: 30_000,
    })
    .toBe(1);
  await page.goto("/payments");
  await expect(page.getByText("Yeterli")).toBeVisible();
  await expect(page.getByText("Ödendi").first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/payments-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.getByRole("button", { name: /^DEMO/ }).first().click();
  await expect(page.getByRole("dialog").getByText("KDV hariç (TRY)")).toBeVisible();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/payments-light.png` });
  await page.getByRole("link", { name: "Ayın raporunu gör" }).click();
  await expect(page.getByRole("heading", { name: "Aylık rapor" })).toBeVisible();
});
