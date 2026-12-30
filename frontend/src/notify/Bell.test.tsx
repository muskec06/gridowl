// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, it } from "vitest";
import type { Notification } from "@/api/notifications";
import { placeOf } from "./Bell";

const item = (kind: Notification["kind"], data: Notification["data"] = {}): Notification => ({
  id: 1,
  kind,
  day: "2026-03-10",
  data,
  created_at: "2026-03-10T08:00:00Z",
  read_at: null,
});

it("leads to the page that solves it, for the unit and the delivery day", () => {
  const about = { unit: "Demo", unit_id: 7, day: "2026-03-11" };
  expect(placeOf(item("offer_due", about))).toBe("/offers?day=2026-03-11&unit=7");
  expect(placeOf(item("forecast_fallback", about))).toBe("/forecast?day=2026-03-11&unit=7");
  expect(placeOf(item("notice_trouble", about))).toBe("/offers?day=2026-03-11&unit=7");
  expect(placeOf(item("notice_trouble", { ...about, plant_id: 3 }))).toBe(
    "/generation/3/plan?day=2026-03-11",
  );
  expect(placeOf(item("readings_late", { count: 2 }))).toBe("/meters");
  expect(placeOf(item("job_failed", { job: "meter-sync" }))).toBe("/jobs");
});
