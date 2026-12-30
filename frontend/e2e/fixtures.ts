// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { test as base } from "@playwright/test";

export { expect } from "@playwright/test";
export const SHOTS = "../out/screenshots";
export const DEMO = { email: "demo@example.com", password: "demo-only-password" };

/** `page` is signed in as the demo admin. */
export const test = base.extend<{ signedIn: void }>({
  signedIn: [
    async ({ page }, use) => {
      await page.request.post("/api/login", { data: DEMO });
      await use();
    },
    { auto: true },
  ],
});
