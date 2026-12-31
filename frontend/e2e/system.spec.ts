// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, SHOTS, test } from "./fixtures";

test("backups in the settings", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/settings?tab=system");
  await expect(page.getByText("Yedekleme kurulu değil")).toBeVisible();
  // the test server runs on SQLite, which has no backups; scripts/image_check.sh makes real ones
  await page.route("**/api/backups", (route) =>
    route.fulfill({
      json: {
        on: true,
        late: false,
        busy: false,
        failed_at: null,
        backups: [0, 1, 2].map((n) => ({
          at: new Date(Date.UTC(2026, 2, 12 - n, 23, 30)).toISOString(),
          size: 18_400_000 - n * 120_000,
        })),
      },
    }),
  );
  await page.reload();
  await expect(page.getByText("Güncel")).toBeVisible();
  await expect(page.getByText("13.03.2026 02:30")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/system-dark.png` });
  await page.getByRole("button", { name: "Açık temaya geç" }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/system-light.png` });
});
