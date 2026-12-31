// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("an offer from the forecast, corrected, approved, and a second version", async ({ page }) => {
  const login = { email: "forecast@example.com", password: "demo-only-password" };
  await page.request.post("/api/login", { data: login });
  await page.goto("/offers");
  await page.getByRole("button", { name: "Tahminden oluştur" }).click();
  // the market's limits of the day; nobody types them
  await expect(page.getByText(/^0,00 – [\d.]+,00$/)).toBeVisible();
  const approve = page.getByRole("button", { name: "Onayla" });

  // ten hours from a spreadsheet, the first far from the forecast
  const cell = page.getByLabel("Lot 03:00–04:00");
  await cell.focus();
  await cell.evaluate((input) => {
    const data = new DataTransfer();
    data.setData("text", "90\r\n23\r\n");
    input.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true }));
  });
  await expect(page.getByLabel("Lot 04:00–05:00")).toHaveValue("23");
  await expect(approve).toBeDisabled();
  await page.getByRole("button", { name: "Kaydet" }).click();
  await expect(page.getByText(/Tahminden uzak/).first()).toBeVisible();
  await page.getByRole("button", { name: "Kapat" }).click();
  await page.setViewportSize({ width: 1440, height: 1250 });
  await page.screenshot({ path: `${SHOTS}/offer-dark.png` });
  await approve.click();
  await expect(page.getByText("Teklif onaylandı")).toBeVisible();
  await expect(page.getByLabel("Lot 03:00–04:00")).toHaveCount(0);

  for (const [button, file] of [
    ["Saatlik teklif (Excel)", /^GOP_.*_v1\.xlsx$/],
    ["KGÜP (CSV)", /^KGUP_.*_v1\.csv$/],
  ] as const) {
    const saved = page.waitForEvent("download");
    await page.getByRole("button", { name: button }).click();
    expect((await saved).suggestedFilename()).toMatch(file);
    await expect(page.getByRole("listitem").filter({ hasText: file.source.slice(1, 5) })).toBeVisible();
  }
  await page.getByRole("button", { name: "Kapat" }).first().click();
  await page.screenshot({ path: `${SHOTS}/offer-files.png` });

  await page.getByRole("button", { name: "Kopyala ve düzelt" }).click();
  await expect(page.getByRole("heading", { name: "Sürüm 2" })).toBeVisible();
  await expect(page.getByLabel("Lot 04:00–05:00")).toHaveValue("23");
  const compare = page.getByRole("button", { name: "Sürüm 1 ile karşılaştır" });
  await compare.click();
  await expect(compare).toHaveAttribute("aria-pressed", "true");
  await page.getByLabel("Lot 03:00–04:00").fill("22");
  await expect(page.getByRole("row", { name: /03:00–04:00/ })).toContainText("-68");
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300); // the colour change is animated
  await page.screenshot({ path: `${SHOTS}/offer-light.png` });

  // a past day without an offer leads to the nearest one
  await page.goto("/offers?day=2020-01-05");
  await page.getByRole("button", { name: /^En yakın teklif: / }).click();
  await expect(page).not.toHaveURL(/2020-01-05/);
  await expect(page.getByRole("heading", { name: /^Sürüm \d/ })).toBeVisible();
});
