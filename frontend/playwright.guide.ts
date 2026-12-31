// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
// The browser part of scripts/guide_check.sh: a real installation behind HTTPS.
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./guide",
  timeout: 60_000,
  outputDir: "../out/playwright-guide",
  reporter: "line",
  use: {
    baseURL: "https://gridowl.example",
    ignoreHTTPSErrors: true,
    locale: "tr-TR",
    actionTimeout: 5000,
    viewport: { width: 1440, height: 1000 },
    launchOptions: {
      args: ["--host-resolver-rules=MAP gridowl.example 127.0.0.1"],
    },
  },
});
