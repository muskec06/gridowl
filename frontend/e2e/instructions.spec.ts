// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

const LOOP = { email: "loop@example.com", password: "demo-only-password" };

test("instructions stand beside the plan", async ({ page }) => {
  await page.request.post("/api/login", { data: LOOP });
  const plants = await (await page.request.get("/api/plants")).json();
  const river = plants.find((row: { name: string }) => row.name === "Demo River Plant");
  const day = new Date(Date.now() + (3 + 216) * 3_600_000).toISOString().slice(0, 10);
  const body = { plant_id: river.id, day, source: "manual" };
  const plan = await (await page.request.post("/api/plans", { data: body })).json();
  const mw = Array.from({ length: 24 }, (_, i) => (i > 16 && i < 22 ? 4.5 : 3));
  await page.request.put(`/api/plans/${plan.id}`, { data: { mw, note: null } });
  await page.request.post(`/api/plans/${plan.id}/approve`);
  // a day to come has no instructions yet, so the answer is made here
  const row = (number: string, regulation: string, from: string, to: string, megawatts: number) => ({
    number,
    regulation,
    start_at: `${day}T${from}:00+03:00`,
    end_at: `${day}T${to}:00+03:00`,
    megawatts,
  });
  await page.route("**/api/system-notice/instructions?*", (route) =>
    route.fulfill({
      json: {
        connected: true,
        items: [row("1-1", "down", "03:00", "04:30", 1), row("1-2", "up", "19:20", "20:45", 1.5)],
        change: Array.from({ length: 24 }, (_, i) => ({ 3: -1, 4: -0.5, 19: 1, 20: 1.125 })[i] ?? 0),
        plants: 1,
      },
    }),
  );
  await page.setViewportSize({ width: 1440, height: 1300 });
  await page.goto(`/generation/${river.id}/plan?day=${day}`);
  await expect(page.getByRole("heading", { name: "Sistem işletmecisinin talimatları" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "Yük al (YAL)" })).toBeVisible();
  await expect(page.getByRole("row", { name: /^20:00–21:00/ })).toContainText("1,13");
  await expect(page.locator("canvas").first()).toBeVisible();
  await page.waitForTimeout(500); // the chart draws itself
  await page.screenshot({ path: `${SHOTS}/instructions-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${SHOTS}/instructions-light.png` });
});
