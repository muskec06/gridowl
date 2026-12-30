// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("a plant's plan from the available power to the KGÜP file", async ({ page }) => {
  const login = { email: "loop@example.com", password: "demo-only-password" };
  await page.request.post("/api/login", { data: login });
  await page.setViewportSize({ width: 1440, height: 1000 });
  // three days ahead: another check walks through tomorrow
  const day = new Date(Date.now() + (3 + 72) * 3_600_000).toISOString().slice(0, 10);
  const plants = await (await page.request.get("/api/plants")).json();
  const river = plants.find((p: { name: string }) => p.name === "Demo River Plant");
  const outage = {
    plant_id: river.id,
    reason: "maintenance",
    start_at: `${day}T08:00:00+03:00`,
    end_at: `${day}T12:00:00+03:00`,
    available_mw: 2.5,
  };
  expect((await page.request.post("/api/outages", { data: outage })).ok()).toBe(true);

  await page.goto(`/?day=${day}`);
  await page.getByRole("link", { name: "KGÜP dosyası alındı" }).last().click();
  await expect(page.getByText("Bu gün için plan yok")).toBeVisible();
  await page.getByRole("button", { name: "Emre amade güçten oluştur" }).click();
  const hour = (n: string) => page.getByRole("textbox", { name: `Plan (MW) ${n}` });
  await expect(hour("08:00–09:00")).toHaveValue("2,5");
  await expect(hour("12:00–13:00")).toHaveValue("6,4");

  const save = page.getByRole("button", { name: "Kaydet" });
  await hour("09:00–10:00").fill("3");
  await expect(save).toBeDisabled(); // more than the plant can give
  await expect(page.getByText("Emre amade gücün üstünde. Saatler: 09")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/plan-dark.png` });
  await hour("09:00–10:00").fill("2");
  await hour("00:00–01:00").fill("4.5");
  await save.click();
  await expect(page.getByText("Kaydedildi")).toBeVisible();
  await page.getByRole("button", { name: "Onayla" }).click();
  const saved = page.waitForEvent("download");
  await page.getByRole("button", { name: "KGÜP (CSV)" }).click();
  expect((await saved).suggestedFilename()).toBe(`KGUP_${day}_Demo-River-Plant_v1.csv`);
  await expect(page.getByText(`KGUP_${day}_Demo-River-Plant_v1.csv`)).toBeVisible();
  await expect(page.getByRole("row", { name: /^00:00–01:00/ })).toContainText("4,5");
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300); // the colour change is animated
  await page.screenshot({ path: `${SHOTS}/plan-light.png` });

  await page.goto(`/?day=${day}`);
  await expect(page.getByText("1 / 1")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/today-plants.png` });
});
