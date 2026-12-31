// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

/** Market day so many days ago. */
const day = (back: number) =>
  new Date(Date.now() + 3 * 3_600_000 - back * 86_400_000).toISOString().slice(0, 10);

test("what the plants made, and hours above the installed power", async ({ page }) => {
  const login = { email: "forecast@example.com", password: "demo-only-password" };
  await page.request.post("/api/login", { data: login });
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/generation");
  await expect(page.getByRole("heading", { name: "Demo Solar Plant" })).toBeVisible();

  const meters = await (await page.request.get("/api/meters")).json();
  for (const meter of meters.filter((m: { kind: string }) => m.kind === "generation")) {
    for (const back of [365, 0]) {
      const range = { first: day(back + 31), last: day(back) };
      const answer = await page.request.post(`/api/meters/${meter.id}/sync`, { data: range });
      expect(answer.ok()).toBe(true);
    }
  }
  await page.reload();
  await expect(page.getByText(/geçen yıl aynı günler/).first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/generation-dark.png` });

  // the demo plants never exceed their power: say it is less than the best hour of the week
  const plants = await (await page.request.get("/api/plants")).json();
  const river = plants.find((p: { name: string }) => p.name === "Demo River Plant");
  const url = `/api/plants/${river.id}/readings?from=${day(6)}&to=${day(0)}`;
  const hours: { generation_mwh: number | null }[] = await (await page.request.get(url)).json();
  const best = Math.max(...hours.map((hour) => hour.generation_mwh ?? 0));
  expect(best).toBeGreaterThan(0);
  const change = { ...river, installed_mw: best * 0.98 };
  await page.request.put(`/api/plants/${river.id}`, { data: change });
  await page.reload();

  await page.getByRole("link", { name: "Demo River Plant" }).click();
  await expect(page.getByText(/saatte kurulu gücün üstünde/)).toBeVisible();
  await expect(page.getByRole("img", { name: "Üretim, MWh" })).toBeVisible();
  // an outage that runs and one that comes
  const add = page.getByRole("button", { name: "Kesinti ekle" });
  await add.click();
  await page.getByLabel("Başlangıç").fill(day(2));
  await page.getByLabel("Saat", { exact: true }).first().fill("8:00");
  await page.getByRole("spinbutton", { name: /Emre amade/ }).fill("99");
  await page.getByLabel("Neden").selectOption("Arıza");
  await page.getByRole("button", { name: "Kaydet" }).click();
  await expect(page.getByText("Santralin kurulu gücünden fazla.")).toBeVisible();
  await page.getByRole("spinbutton", { name: /Emre amade/ }).fill("1.5");
  await page.getByRole("button", { name: "Kaydet" }).click();
  await expect(page.getByRole("cell", { name: "Sürüyor" })).toBeVisible();
  await add.click();
  await page.getByLabel("Başlangıç").fill(day(-3));
  await page.getByLabel("Saat", { exact: true }).first().fill("08:30");
  await page.getByLabel("Bitiş").fill(day(-4));
  await page.getByLabel("Saat", { exact: true }).last().fill("17:00");
  await page.getByRole("button", { name: "Kaydet" }).click();
  await expect(page.getByRole("cell", { name: "Planlı" })).toBeVisible();
  await expect(page.getByRole("img", { name: "Emre amade güç (MW), MW" })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/plant-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300); // the colour change is animated
  await page.screenshot({ path: `${SHOTS}/plant-light.png` });
  await page.request.put(`/api/plants/${river.id}`, { data: river });
  await page.getByRole("link", { name: "Üretim" }).first().click();
  await expect(page.getByText("Arıza: 1,50 MW, bitişi belirsiz")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/generation-light.png` });
});
