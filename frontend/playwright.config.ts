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
  use: {
    baseURL: "http://127.0.0.1:4173",
    viewport: { width: 1280, height: 800 },
    timezoneId: "Europe/Istanbul",
    launchOptions: existsSync(local) ? { executablePath: local } : {},
  },
  webServer: {
    command: "npm run build && npx vite preview --host 127.0.0.1 --port 4173 --strictPort",
    url: "http://127.0.0.1:4173",
    reuseExistingServer: false,
  },
});
