// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
// Fresh database, seeded demo admin, backend serving the built frontend on port 4173.
import { spawn, spawnSync } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const env = {
  ...process.env,
  PYTHONPATH: "..",
  GRIDOWL_DATABASE_URL: `sqlite:///${join(mkdtempSync(join(tmpdir(), "gridowl-e2e-")), "e2e.db")}`,
  GRIDOWL_ADMIN_EMAIL: "demo@example.com",
  GRIDOWL_ADMIN_PASSWORD: "demo-only-password",
  GRIDOWL_ORGANIZATION: "Demo Enerji",
};
const options = { cwd: "../backend", env, stdio: "inherit" };
const python = (...args) => ["uv", ["run", "--no-sync", "python", "-m", ...args], options];

for (const module of ["gridowl.migrate", "gridowl.seed", "sim.demo.seed"]) {
  if (spawnSync(...python(module)).status !== 0) process.exit(1);
}
const server = spawn(
  ...python("uvicorn", "--factory", "gridowl.app:create_app", "--port", "4173", "--log-level", "warning"),
);
for (const signal of ["SIGTERM", "SIGINT"]) process.on(signal, () => server.kill(signal));
server.on("exit", (code) => process.exit(code ?? 0));
