// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { existsSync } from "node:fs";
import { defineConfig } from "@playwright/test";

// The development container ships its own Chromium.
const local = "/opt/pw-browsers/chromium";

export default defineConfig({
  testDir: "e2e",
  outputDir: "../out/playwright",
  reporter: "line",
  timeout: 15_000,
  workers: process.env.CI ? 2 : 4,
  use: {
    baseURL: "http://127.0.0.1:4173",
    actionTimeout: 5_000,
    viewport: { width: 1280, height: 800 },
    timezoneId: "Europe/Istanbul",
    launchOptions: existsSync(local) ? { executablePath: local } : {},
  },
  webServer: {
    command: "npm run build && node e2e/server.mjs",
    url: "http://127.0.0.1:4173/api/health",
    reuseExistingServer: false,
    timeout: 120_000, // the build and the demo data come first
  },
});
