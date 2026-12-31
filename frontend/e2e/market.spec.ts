// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

/** Market day so many days ago. */
const day = (back: number) =>
  new Date(Date.now() + 3 * 3_600_000 - back * 86_400_000).toISOString().slice(0, 10);

test("a plant's day: prices, income, outage, plan, KGÜP file", async ({ page }) => {
  test.setTimeout(60_000); // a whole day in one walk
  const login = { email: "loop@example.com", password: "demo-only-password" };
  await page.request.post("/api/login", { data: login });
  await page.setViewportSize({ width: 1440, height: 1000 });
  const meters = await (await page.request.get("/api/meters")).json();
  for (const meter of meters.filter((m: { kind: string }) => m.kind === "generation")) {
    const range = { first: day(3), last: day(1) };
    const answer = await page.request.post(`/api/meters/${meter.id}/sync`, { data: range });
    expect(answer.ok()).toBe(true);
  }

  // the two jobs that fetch the prices
  await page.goto("/jobs");
  for (const name of [/PTF'yi al/, /SMF ve sistem yönünü al/]) {
    const job = page.getByRole("table").first().getByRole("row", { name });
    await job.getByRole("button", { name: "Şimdi çalıştır" }).click();
    await expect(job.getByText("Tamam")).toBeVisible({ timeout: 20_000 });
  }

  // the market of a day whose values are all out
  await page.goto(`/?day=${day(2)}`);
  await page.getByRole("link", { name: "Piyasa" }).click();
  await expect(page.getByRole("img", { name: "PTF, TRY/MWh" })).toBeVisible();
  await expect(page.getByText("24 saatin ortalaması").first()).toBeVisible();
  await expect(page.getByText(/^Enerji açığı: \d+ sa$/)).toBeVisible();
  await expect(page.getByRole("row", { name: /^23:00–24:00/ })).toContainText(/Enerji|Dengede/);
  await page.screenshot({ path: `${SHOTS}/market-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300); // the colour change is animated
  await page.screenshot({ path: `${SHOTS}/market-light.png` });

  // what the plant earned that day
  await page.getByRole("link", { name: "Üretim" }).first().click();
  await page.getByRole("link", { name: "Demo River Plant" }).click();
  const income = page.getByRole("region", { name: "PTF ile gelir (tahmini)" });
  await expect(income.getByText("okuması ve fiyatı olan 24 saat")).toBeVisible();
  await expect(income.getByText(/^\d+\.\d{3}\s*TRY$/)).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/plant-income-light.png` });
  await page.getByRole("button", { name: "Koyu temaya geç" }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/plant-income-dark.png` });

  // a day to come: less water, so a smaller plan; five days ahead, away from other checks
  const ahead = day(-5);
  await page.getByRole("button", { name: "Kesinti ekle" }).click();
  await page.getByLabel("Başlangıç").fill(ahead);
  await page.getByLabel("Saat", { exact: true }).first().fill("10:00");
  await page.getByLabel("Bitiş").fill(ahead);
  await page.getByLabel("Saat", { exact: true }).last().fill("14:00");
  await page.getByRole("spinbutton", { name: /Emre amade/ }).fill("1");
  await page.getByLabel("Neden").selectOption({ index: 1 });
  await page.getByRole("button", { name: "Kaydet" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await page.getByLabel("Tarih seç").fill(ahead);
  await page.getByRole("link", { name: "Üretim planı" }).click();
  await page.getByRole("button", { name: "Emre amade güçten oluştur" }).click();
  await expect(page.getByRole("textbox", { name: "Plan (MW) 11:00–12:00" })).toHaveValue(/^1(,0)?$/);
  await page.getByRole("button", { name: "Onayla" }).click();
  const saved = page.waitForEvent("download");
  await page.getByRole("button", { name: "KGÜP (CSV)" }).click();
  expect((await saved).suggestedFilename()).toBe(`KGUP_${ahead}_Demo-River-Plant_v1.csv`);
  await page.getByRole("link", { name: "Bugün" }).first().click();
  await expect(page.getByText("1 / 1")).toBeVisible();

  // prices that are not out yet
  await page.goto(`/market?day=${ahead}`);
  await expect(page.getByText("Henüz piyasa verisi yok")).toBeVisible();
  await page.getByRole("button", { name: "Bugünü göster" }).click();
  await expect(page.getByRole("img", { name: "PTF, TRY/MWh" })).toBeVisible();
});
