// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react-swc";
import tailwind from "tailwindcss";
import { defineConfig } from "vitest/config";
import tailwindConfig from "./tailwind.config";

const proxy = { "/api": process.env.GRIDOWL_BACKEND ?? "http://127.0.0.1:8000" };

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  css: { postcss: { plugins: [tailwind(tailwindConfig)] } },
  server: { proxy },
  preview: { proxy },
  test: { environment: "happy-dom", include: ["src/**/*.test.{ts,tsx}"], css: false },
});
