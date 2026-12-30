// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

for (const theme of ["dark", "light"] as const) {
  test(`meters: list, detail and form in the ${theme} theme`, async ({ page }) => {
    await page.addInitScript((value) => localStorage.setItem("gridowl.theme", value), theme);
    await page.goto("/meters");
    await expect(page.getByRole("table").last().getByRole("link", { name: "Demo Mall" })).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/meters-${theme}.png` });
    await page.getByRole("table").last().getByRole("link", { name: "Demo Mall" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Demo Mall" })).toBeVisible();
    await expect(page.getByText("90000001", { exact: true })).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/meter-${theme}.png` });
    await page.getByRole("button", { name: "Düzenle" }).click();
    await expect(page.getByRole("dialog").getByLabel("Uzlaştırma birimi")).toHaveValue(/\d+/);
    await page.screenshot({ path: `${SHOTS}/meter-form-${theme}.png` });
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toBeHidden();
  });
}

test("add a site, see the server's answer to a duplicate", async ({ page }) => {
  await page.goto("/settings?tab=sites");
  for (const expected of ["Kaydedildi", "Aynı ad ya da kodla bir kayıt var."]) {
    await page.getByRole("button", { name: "Tesis ekle" }).click();
    const form = page.getByRole("dialog");
    await form.getByLabel("Ad").fill("Yeni tesis");
    await form.getByLabel("Enlem").fill("40.5");
    await form.getByLabel("Boylam").fill("30.25");
    await form.getByRole("button", { name: "Kaydet" }).click();
    await expect(page.getByText(expected)).toBeVisible();
  }
});

test("filter and sort live in the address, export gives a workbook", async ({ page }) => {
  await page.goto("/meters");
  await page.getByRole("searchbox").fill("demo m");
  await expect(page).toHaveURL(/meters\.q=demo/);
  await expect(page.getByRole("table").last().getByRole("row")).toHaveCount(2);
  await page.getByRole("button", { name: "Ad", exact: true }).click();
  await expect(page).toHaveURL(/meters\.sort=name/);
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Excel", exact: true }).click();
  expect((await download).suggestedFilename()).toBe("meters.xlsx");
});

test("command palette goes to pages and days", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.keyboard.press("Control+k");
  await page.getByRole("combobox").fill("tekl");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/offers/);
  await page.keyboard.press("Control+k");
  await page.getByRole("combobox").fill("15.01.2027");
  await page.keyboard.press("Enter");
  await expect(page.getByText("15 Ocak 2027 Cuma")).toBeVisible();
});
