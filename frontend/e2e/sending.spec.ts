// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { DEMO, expect, SHOTS, test } from "./fixtures";
import { PHONE, small, wider } from "./phone";

const AT_MARKET = "http://127.0.0.1:4174/gop-servis/rest";

/** The simulated market is closed for tomorrow after noon, so the offer is for three days ahead. */
function dayAhead(): string {
  const day = new Date(Date.now() + 3 * 24 * 3_600_000);
  return day.toLocaleDateString("en-CA", { timeZone: "Europe/Istanbul" });
}

test("an approved offer goes to the market once, after its total was typed", async ({ page }) => {
  test.setTimeout(30_000);
  await page.request.post("/api/login", { data: DEMO });
  const units = await (await page.request.get("/api/settlement-units")).json();
  const unit = units.find((row: { direction: string }) => row.direction === "consumption");
  const day = dayAhead();
  const body = { settlement_unit_id: unit.id, day, source: "manual", lots: Array(24).fill(20) };
  await page.request.post("/api/offers", { data: body });
  const connection = {
    name: "Gün öncesi",
    kind: "gop",
    base_url: AT_MARKET,
    user_name: "demo",
    password: "demo",
    party_id: unit.party_id,
    mode: "approve",
  };
  const made = await page.request.post("/api/connector-accounts", { data: connection });
  expect(made.status()).toBe(201);

  // checked, approved and nearly sent on a phone
  await page.setViewportSize(PHONE);
  await page.goto(`/offers?day=${day}&unit=${unit.id}`);
  const approve = page.getByRole("button", { name: "Onayla" });
  await expect(approve).toBeInViewport();
  await page.waitForLoadState("networkidle");
  expect([await wider(page), await small(page)]).toEqual([[], []]);
  await page.screenshot({ path: `${SHOTS}/phone-offer.png` });
  await page.locator("main").screenshot({ path: `${SHOTS}/phone-offer-main.png` });
  await approve.click();
  await expect(page.getByText("Teklif onaylandı")).toBeVisible();
  await page.getByRole("button", { name: "Piyasaya gönder" }).click();
  await page.getByLabel(/net toplam lotu yazın/).fill("480");
  await expect(page.getByRole("button", { name: "Gönder", exact: true })).toBeInViewport({ ratio: 1 });
  expect(await small(page)).toEqual([]);
  await page.screenshot({ path: `${SHOTS}/phone-send.png` });

  await page.setViewportSize({ width: 1440, height: 1100 });
  await page.goto(`/offers?day=${day}&unit=${unit.id}`);
  await expect(page.getByText("Bu gün için gönderim yapılmadı.")).toBeVisible();
  await page.getByRole("button", { name: "Piyasaya gönder" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText("Piyasada: yok")).toBeVisible();
  const send = dialog.getByRole("button", { name: "Gönder", exact: true });
  await expect(send).toBeDisabled();
  await dialog.getByLabel(/net toplam lotu yazın/).fill("48");
  await expect(send).toBeDisabled();
  await dialog.getByLabel(/net toplam lotu yazın/).fill("480");
  await page.screenshot({ path: `${SHOTS}/send-dialog.png` });
  await send.click();
  await expect(dialog).toBeHidden();
  await expect(page.getByText("Teklif piyasada").first()).toBeVisible();
  await expect(page.getByText(/piyasa sürümü 1/)).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/send-done.png` });

  await page.getByRole("button", { name: "Piyasaya gönder" }).click();
  await expect(dialog.getByText("Bu sayıların aynısı zaten sistemde.")).toBeVisible();
  await expect(send).toHaveCount(0);
  await page.goto(`/?day=${day}`);
  const step = page.getByRole("listitem").filter({ hasText: "Teklif piyasada" });
  await expect(step.getByText("Tamam", { exact: true })).toBeVisible();
});

test("the matching result stands beside the offer", async ({ page }) => {
  await page.request.post("/api/login", { data: DEMO });
  // the simulated market has results only for days that are closed, so the answer is made here
  const hours = Array.from({ length: 24 }, (_, i) => {
    const lots = i === 18 ? 41 : 40 + (i % 5) * 3;
    const price = 1900 + 45 * i;
    return {
      hour: new Date(Date.UTC(2026, 11, 28, 21 + i)).toISOString(),
      offered_lots: 40 + (i % 5) * 3,
      forecast_mwh: 4.02 + (i % 5) * 0.29,
      lots,
      price,
      amount: (lots / 10) * price,
      published_price: i === 7 ? price - 12.5 : price,
      price_differs: i === 7,
    };
  });
  await page.route("**/api/market-offer/result?*", (route) =>
    route.fulfill({ json: { participant: "Demo Supply", connected: true, hours } }),
  );
  await page.setViewportSize({ width: 1440, height: 1500 });
  await page.goto("/offers?day=2026-12-29");
  const heading = page.getByRole("heading", { name: "Eşleşme sonucu" });
  await expect(heading).toBeVisible();
  await expect(page.getByText(/Eşleşen miktar tekliften farklı\. Saatler: 18/)).toBeVisible();
  await expect(page.getByText(/yayımlanandan farklı\. Saatler: 07/)).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/result-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300); // the colour change is animated
  await page.screenshot({ path: `${SHOTS}/result-light.png` });
});
