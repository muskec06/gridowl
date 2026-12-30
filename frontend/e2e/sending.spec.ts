// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { DEMO, expect, SHOTS, test } from "./fixtures";

const AT_MARKET = "http://127.0.0.1:4174/gop-servis/rest";

/** The simulated market is closed for tomorrow after noon, so the offer is for three days ahead. */
function dayAhead(): string {
  const day = new Date(Date.now() + 3 * 24 * 3_600_000);
  return day.toLocaleDateString("en-CA", { timeZone: "Europe/Istanbul" });
}

test("an approved offer goes to the market once, after its total was typed", async ({ page }) => {
  await page.request.post("/api/login", { data: DEMO });
  const units = await (await page.request.get("/api/settlement-units")).json();
  const unit = units.find((row: { direction: string }) => row.direction === "consumption");
  const day = dayAhead();
  const body = { settlement_unit_id: unit.id, day, source: "manual", lots: Array(24).fill(20) };
  const offer = await (await page.request.post("/api/offers", { data: body })).json();
  const change = { lots: body.lots, min_price: 0, max_price: 3400, note: null };
  await page.request.put(`/api/offers/${offer.id}`, { data: change });
  await page.request.post(`/api/offers/${offer.id}/approve`);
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
  await expect(dialog.getByText("Bu teklifin aynısı zaten piyasada.")).toBeVisible();
  await expect(send).toHaveCount(0);
  await page.goto(`/?day=${day}`);
  const step = page.getByRole("listitem").filter({ hasText: "Teklif piyasada" });
  await expect(step.getByText("Tamam", { exact: true })).toBeVisible();
});
