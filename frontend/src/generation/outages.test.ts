// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, test } from "vitest";
import type { Outage } from "@/api/generation";
import { fromClock, toClock } from "@/lib/day";
import { lowestNow, sortOutages } from "./outages";

const NOW = Date.parse("2026-03-10T12:00:00Z");
const outage = (id: number, start: string, end: string | null, mw = 0, withdrawn = false) =>
  ({
    id,
    plant_id: 1,
    start_at: `2026-03-${start}:00Z`,
    end_at: end && `2026-03-${end}:00Z`,
    available_mw: mw,
    reason: "fault",
    note: null,
    withdrawn,
  }) satisfies Outage;

test("running outages come first, then the next, then the newest past one", () => {
  const rows = [
    outage(1, "01T00:00", "02T00:00"),
    outage(2, "20T00:00", null),
    outage(3, "09T00:00", null),
    outage(4, "12T00:00", "13T00:00"),
    outage(5, "05T00:00", "10T12:00"), // ends now
    outage(6, "10T00:00", null, 0, true),
  ];
  expect(sortOutages(rows, NOW).map((row) => row.id)).toEqual([3, 4, 2, 5, 1, 6]);
});

test("the lowest running outage of the plant counts", () => {
  const rows = [
    outage(1, "09T00:00", null, 3),
    outage(2, "10T00:00", "11T00:00", 1),
    outage(3, "09T00:00", null, 0, true),
    { ...outage(4, "09T00:00", null), plant_id: 2 },
  ];
  expect(lowestNow(rows, 1, NOW)?.id).toBe(2);
  expect(lowestNow(rows, 3, NOW)).toBeUndefined();
});

test("clock time in Türkiye and back", () => {
  expect(toClock("2026-03-09T21:30:00Z")).toBe("2026-03-10T00:30");
  expect(fromClock("2026-03-10T00:30")).toBe("2026-03-09T21:30:00.000Z");
  expect(fromClock("2015-01-10T00:30")).toBe("2015-01-09T22:30:00.000Z"); // was UTC+2 then
});
