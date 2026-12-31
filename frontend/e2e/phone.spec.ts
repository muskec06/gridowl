// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Page } from "@playwright/test";
import { DEMO, expect, SHOTS, test } from "./fixtures";
import { PHONE, small, wider } from "./phone";

const READER = { email: "forecast@example.com", password: "demo-only-password" };
test.use({ viewport: PHONE, hasTouch: true });

const open = async (page: Page, path: string) => {
  await page.goto(path);
  await page.waitForLoadState("networkidle");
};

const PAGES = [
  "/", "/meters", "/forecast", "/offers", "/generation", "/market", "/imbalance",
  "/settlement", "/report", "/shadow", "/payments", "/jobs", "/nowhere",
];
const TABS = [
  "sites", "parties", "holidays", "connections", "gateways", "notifications", "users", "audit",
];

test("no page is wider than a phone", async ({ page }) => {
  test.setTimeout(60_000);
  await page.request.post("/api/login", { data: READER });
  const found: Record<string, string[]> = {};
  for (const path of [...PAGES, ...TABS.map((tab) => `/settings?tab=${tab}`)]) {
    await open(page, path);
    const out = await wider(page);
    if (out.length > 0) found[path] = out;
    if (process.env.PHONE_SHOTS)
      await page.screenshot({ path: `${SHOTS}/phone${path.replace(/\W+/g, "-")}.png` });
  }
  expect(found).toEqual({});
});

test("what only the host sees, on a phone", async ({ page }) => {
  await page.request.post("/api/login", { data: DEMO });
  for (const tab of ["parameters", "system"]) {
    await open(page, `/settings?tab=${tab}`);
    await expect(page.getByRole("tab", { selected: true })).toBeInViewport({ ratio: 0.9 });
    expect(await wider(page), tab).toEqual([]);
    if (process.env.PHONE_SHOTS) await page.screenshot({ path: `${SHOTS}/phone-host-${tab}.png` });
  }
});

test("meters and plants on a phone", async ({ page }) => {
  test.setTimeout(30_000);
  const plants = (await (await page.request.get("/api/plants")).json()) as { id: number }[];
  const meters = (await (await page.request.get("/api/meters")).json()) as { id: number }[];
  for (const path of [
    `/meters/${meters[0]!.id}`,
    `/generation/${plants[0]!.id}`,
    `/generation/${plants[0]!.id}/plan`,
    "/offers",
    "/",
  ]) {
    await open(page, path);
    expect(await wider(page), path).toEqual([]);
  }
});

test("menu, day and notifications for a thumb", async ({ page }) => {
  await page.request.post("/api/login", { data: READER });
  await open(page, "/");
  expect(await small(page)).toEqual([]);
  await page.screenshot({ path: `${SHOTS}/phone-today-dark.png` });
  await page.getByRole("button", { name: "Menüyü aç" }).tap();
  await page.screenshot({ path: `${SHOTS}/phone-menu-dark.png` });
  await page.getByRole("dialog").getByRole("link", { name: "Teklifler" }).tap();
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(page.getByRole("heading", { level: 1, name: "Teklifler" })).toBeVisible();
  await page.waitForLoadState("networkidle");
  expect(await small(page)).toEqual([]);
  await page.getByRole("button", { name: "Kullanıcı menüsü" }).tap();
  await page.getByRole("button", { name: "Açık temaya geç" }).tap();
  await page.keyboard.press("Escape");
  await page.screenshot({ path: `${SHOTS}/phone-offers-light.png` });
  await page.getByRole("button", { name: /bildirim/i }).tap();
  await page.waitForTimeout(300);
  expect(await wider(page)).toEqual([]);
  await page.screenshot({ path: `${SHOTS}/phone-bell-light.png` });
});

test("the app can be put on the home screen", async ({ page }) => {
  await page.goto("/");
  const link = await page.locator("link[rel=manifest]").getAttribute("href");
  const manifest = (await (await page.request.get(link!)).json()) as { icons: { src: string }[] };
  for (const { src } of manifest.icons) {
    expect((await page.request.get(src)).headers()["content-type"]).toBe("image/png");
  }
});
