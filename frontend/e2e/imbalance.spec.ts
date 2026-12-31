// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

const READER = { email: "forecast@example.com", password: "demo-only-password" };

test("the imbalance of yesterday and of the month", async ({ page }) => {
  await page.request.post("/api/login", { data: READER });
  await page.goto("/");
  const card = page.getByRole("link", { name: /MWh, ölçülenin %/ }).first();
  await expect(card).toBeVisible();
  await page.setViewportSize({ width: 1440, height: 1500 });
  await card.click();
  await expect(page).toHaveURL(/imbalance\?day=/);
  await expect(page.getByRole("heading", { name: "Dengesizlik", exact: true })).toBeVisible();
  const day = page.getByRole("table").last();
  await expect(day).toContainText("Kendi okumanız");
  await expect(page.locator("canvas").first()).toBeVisible();
  await page.waitForTimeout(500); // the chart draws itself
  await page.screenshot({ path: `${SHOTS}/imbalance-dark.png` });
  await expect(page.getByRole("columnheader", { name: "Maliyet (TRY)" }).first()).toBeInViewport({ ratio: 1 });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${SHOTS}/imbalance-light.png` });
});

test("hours outside the schedule and what they cost", async ({ page }) => {
  await page.request.post("/api/login", { data: READER });
  // the charge begins with 2027 for consumption, so the answer is made here
  await page.route("**/api/settlement/deviation/month?*", (route) => {
    const day = new URL(route.request().url()).searchParams.get("day")!;
    const row = { unit_id: 1, unit: "Demo Portfolio", direction: "consumption", planned: true };
    const start = Date.parse(`${day}T00:00:00+03:00`);
    const outside = [9, 14].map((hour, i) => ({
      hour: new Date(start + hour * 3_600_000).toISOString(),
      planned_mwh: -7,
      instructed_mwh: 0,
      metered_mwh: i ? -10.1 : -4.2,
      tolerated_mwh: 2.1,
      outside_mwh: i ? 1 : 0.7,
      amount: i ? -25.4 : -16.1,
      provisional: false,
    }));
    const today = { day, at_tpys: false, hours: 24, outside_hours: 2, outside_mwh: 1.7 };
    return route.fulfill({ json: [{ ...row, ...today, amount: -41.5, outside }] });
  });
  await page.setViewportSize({ width: 1440, height: 1900 });
  await page.goto("/imbalance");
  const card = page.locator("section").filter({ hasText: "Plandan sapma (KÜPST)" }).first();
  await expect(card.getByText("ölçülen 24 saatin 2 saati tolerans dışında.")).toBeVisible();
  await expect(card.getByRole("row", { name: /14:00–15:00/ })).toContainText("10,100");
  await expect(card.getByRole("row", { name: /14:00–15:00/ })).toContainText("ödenecek");
  await card.screenshot({ path: `${SHOTS}/deviation-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300);
  await card.screenshot({ path: `${SHOTS}/deviation-light.png` });
});
