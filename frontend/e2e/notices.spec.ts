// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

const LOOP = { email: "loop@example.com", password: "demo-only-password" };
const notice = (kind: string, last: object | null, current = false) => ({ kind, current, last });

test("KGÜP and EAK go to TPYS after the total was typed", async ({ page }) => {
  // the simulated TPYS takes notices only in its windows of the day, so the answers are made here
  await page.request.post("/api/login", { data: LOOP });
  const plants = await (await page.request.get("/api/plants")).json();
  const river = plants.find((row: { name: string }) => row.name === "Demo River Plant");
  const day = new Date(Date.now() + (3 + 96) * 3_600_000).toISOString().slice(0, 10);
  const megawatts = Array.from({ length: 24 }, (_, i) => (i < 6 ? 2.5 : 6.4));
  const sent = {
    state: "confirmed",
    started_at: "2026-12-29T11:20:00Z",
    started_by: "Demo operator",
    checked_at: "2026-12-29T11:20:02Z",
    found: false,
    explanation: "Türbin arızası",
    megawatts,
    error: null,
    message: null,
  };
  const status = (last: object | null) => ({
    participant: "Demo Generation",
    mode: "approve",
    notices: [
      notice("availability", last, last !== null),
      notice("schedule", { ...sent, state: "failed", error: "connector_refused", message: "KGÜP, EAK değerini aşamaz (SIM-4)" }),
    ],
  });
  let now = status(null);
  let body: Record<string, unknown> = {};
  await page.route("**/api/system-notice?*", (route) => route.fulfill({ json: now }));
  await page.route("**/api/system-notice/preview?*", (route) =>
    route.fulfill({
      json: {
        participant: "Demo Generation",
        unit: "Demo River Plant",
        megawatts,
        held: null,
        limit: null,
        lacking: megawatts.map((mw) => Math.round((6.4 - mw) * 10) / 10),
        needs_reason: true,
        justified: true,
        fixed: 3,
        below: [4, 5, 6],
        problems: [],
        seen: "abc",
      },
    }),
  );
  await page.route("**/api/system-notice/send", (route) => {
    body = route.request().postDataJSON();
    now = status(sent);
    return route.fulfill({ json: now });
  });

  await page.setViewportSize({ width: 1440, height: 1100 });
  await page.goto(`/generation/${river.id}/plan?day=${day}`);
  await expect(page.getByRole("heading", { name: "TPYS bildirimleri" })).toBeVisible();
  await expect(page.getByText("KGÜP, EAK değerini aşamaz (SIM-4)")).toBeVisible();
  await page.getByRole("button", { name: /^EAK .*gönder$/ }).click();
  const dialog = page.getByRole("dialog");
  const send = dialog.getByRole("button", { name: "Gönder", exact: true });
  await dialog.getByLabel(/toplam MWh değerini yazın: 130,2/).fill("130,2");
  await expect(send).toBeDisabled(); // the reason is still missing
  await dialog.getByLabel(/Gücün eksik olma nedeni/).selectOption("Dışsal nedenler");
  await expect(send).toBeDisabled(); // and so is the explanation
  await dialog.getByLabel(/^Açıklama/).fill("Türbin arızası");
  await expect(dialog.getByText("Saatler: 03, 04, 05")).toBeVisible();
  await expect(dialog.getByRole("row", { name: /^00:00–01:00/ })).toContainText("2,5");
  await page.waitForTimeout(300); // the drawer moves in
  await page.screenshot({ path: `${SHOTS}/notice-dialog-dark.png` });
  await send.click();
  await expect(dialog).toBeHidden();
  expect(body).toMatchObject({ kind: "availability", seen: "abc", total_mwh: 130.2, reason: "external", explanation: "Türbin arızası" });
  await expect(page.getByText("TPYS'de kayıtlı").first()).toBeVisible();
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300); // the colour change is animated
  await page.screenshot({ path: `${SHOTS}/notices-light.png` });

  now = { ...now, notices: [notice("availability", sent)] };
  await page.goto(`/generation/${river.id}`);
  await expect(page.getByText(/TPYS'deki EAK, kesinti kayıtlarına uymuyor/)).toHaveCount(2);
  await page.screenshot({ path: `${SHOTS}/notices-outdated.png` });
});
