// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
// Fresh database, seeded demo admin, backend serving the built frontend on port 4173,
// the simulators on 4174, their mail server on 4175.
import { spawn, spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const folder = mkdtempSync(join(tmpdir(), "gridowl-e2e-"));
const env = {
  ...process.env,
  PYTHONPATH: "..",
  GRIDOWL_DATABASE_URL: `sqlite:///${join(folder, "e2e.db")}`,
  GRIDOWL_MODEL_DIR: join(folder, "models"),
  GRIDOWL_SECRET_KEY: randomBytes(32).toString("base64url") + "=",
  GRIDOWL_CONNECTOR_HOSTS: '["127.0.0.1:4174"]',
  GRIDOWL_WEATHER_FORECAST_URL: "http://127.0.0.1:4174/weather/v1/forecast",
  GRIDOWL_WEATHER_ARCHIVE_URL: "http://127.0.0.1:4174/weather/v1/archive",
  GRIDOWL_TRANSPARENCY_URL: "http://127.0.0.1:4174/transparency/electricity-service",
  GRIDOWL_TRANSPARENCY_TICKET_URL: "http://127.0.0.1:4174/cas/v1/tickets",
  GRIDOWL_CAS_URL: "http://127.0.0.1:4174/cas/v1/tickets",
  SIM_MAIL_PORT: "4175",
  GRIDOWL_SMTP_PORT: "4175",
  GRIDOWL_ADMIN_EMAIL: "demo@example.com",
  GRIDOWL_ADMIN_PASSWORD: "demo-only-password",
  GRIDOWL_ORGANIZATION: "Demo Enerji",
};
const options = { cwd: "../backend", env, stdio: "inherit" };
const python = (...args) => ["uv", ["run", "--no-sync", "python", "-m", ...args], options];

for (const module of ["gridowl.migrate", "gridowl.seed", "sim.demo.seed", "sim.demo.forecasting"]) {
  if (spawnSync(...python(module)).status !== 0) process.exit(1);
}
const serve = (app, port) =>
  spawn(...python("uvicorn", "--factory", app, "--port", port, "--log-level", "warning"));
const servers = [serve("sim.app:create_app", "4174"), serve("gridowl.app:create_app", "4173")];
const stop = () => servers.forEach((server) => server.kill("SIGTERM"));
for (const signal of ["SIGTERM", "SIGINT"]) process.on(signal, stop);
for (const server of servers) {
  server.on("exit", (code) => {
    stop();
    process.exitCode = code ?? 0;
  });
}
