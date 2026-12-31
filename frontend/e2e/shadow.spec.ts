// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";
import { PHONE, wider } from "./phone";

const READER = { email: "forecast@example.com", password: "demo-only-password" };

test("both offers of a month, a day entered and taken back", async ({ page }) => {
  test.setTimeout(60_000);
  await page.request.post("/api/login", { data: READER });
  const units = (await (await page.request.get("/api/settlement-units")).json()) as {
    id: number;
    direction: string;
  }[];
  const unit = units.find((row) => row.direction === "consumption")!.id;
  // the day before yesterday has its prices and readings, whatever the date
  const day = new Date(Date.now() + 3 * 3600e3 - 2 * 86400e3).toISOString().slice(0, 10);
  const at = `/shadow?unit=${unit}&month=${day.slice(0, 7)}-01`;
  await page.goto(`${at}&day=${day}`);
  await expect(page.getByText("En çok fark olan günler")).toBeVisible();
  await expect(page.getByRole("img", { name: /Ölçülen/ })).toBeVisible();
  for (const theme of ["dark", "light"]) {
    await page.evaluate((to) => localStorage.setItem("gridowl.theme", to), theme);
    await page.reload();
    await expect(page.locator("canvas")).toBeVisible();
    await page.waitForTimeout(600);
    await page.screenshot({ path: `${SHOTS}/shadow-${theme}.png`, fullPage: true });
  }

  await page.getByRole("button", { name: "Verilen teklifi gir" }).click();
  const drawer = page.getByRole("dialog");
  await expect(drawer.getByRole("button", { name: "Bu günü sil" })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/shadow-drawer.png` });
  const got = page.waitForEvent("download");
  await drawer.getByRole("button", { name: /Dosyayı indir/ }).click();
  const file = await (await got).path();

  await drawer.getByRole("button", { name: "Bu günü sil" }).click();
  await expect(page.getByText("Gün silindi")).toBeVisible();
  await expect(drawer.getByRole("button", { name: "Bu günü sil" })).toHaveCount(0);
  await drawer.locator("input[type=file]").setInputFiles({
    name: "ay.xlsx",
    mimeType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    buffer: (await import("node:fs")).readFileSync(file),
  });
  await expect(page.getByText(/gün okundu, 1 gün değişti/)).toBeVisible();
  await expect(drawer.getByRole("button", { name: "Bu günü sil" })).toBeVisible();

  await page.setViewportSize(PHONE);
  // the chart is drawn anew once it was told of its new width
  await expect.poll(() => wider(page)).toEqual([]);
});
