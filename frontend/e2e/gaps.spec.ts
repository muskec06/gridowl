// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("hours that are late are filled and shown as such", async ({ page }) => {
  // the simulated portal is two hours behind: a meter that expects no delay is always late
  const meters = await (await page.request.get("/api/meters")).json();
  const meter = meters.find((m: { name: string }) => m.name === "Demo River Plant meter");
  await page.request.put(`/api/meters/${meter.id}`, { data: { ...meter, arrival_hours: 0 } });

  await page.goto("/meters");
  await expect(page.getByRole("heading", { name: /Geciken sayaçlar/ })).toBeVisible();
  await page.goto(`/meters/${meter.id}`);
  await page.getByRole("button", { name: "Son 7 günü al" }).click();
  await expect(page.getByRole("img", { name: "Üretim, MWh" })).toBeVisible();

  const jobs = await (await page.request.get("/api/jobs")).json();
  const fill = jobs.find((job: { kind: string }) => job.kind === "fill-gaps");
  await page.request.post(`/api/jobs/${fill.id}/run`, { data: {} });
  await expect(async () => {
    await page.reload();
    await expect(page.getByText("Doldurma değeri").first()).toBeVisible({ timeout: 1000 });
  }).toPass({ timeout: 12_000 });
  await page.getByRole("button", { name: "Başlangıç" }).click();
  await page.getByRole("button", { name: "Başlangıç" }).click();
  await expect(page.getByRole("row").nth(1)).toContainText("Dolduruldu");
  await page.screenshot({ path: `${SHOTS}/readings-dark.png` });

  await page.getByRole("button", { name: "Son 90 gün" }).click();
  await expect(page.getByText(/^\d+ \/ [78]$/)).toBeVisible();
});
