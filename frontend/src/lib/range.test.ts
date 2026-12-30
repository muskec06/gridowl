// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { describe, expect, it } from "vitest";
import { daysIn, lastDays, stepFor } from "./range";

describe("day range", () => {
  it("includes both ends", () => {
    expect(lastDays(7, "2026-03-03")).toEqual({ from: "2026-02-25", to: "2026-03-03" });
    expect(daysIn(lastDays(7, "2026-03-03"))).toBe(7);
  });

  it("chooses a step that keeps the chart readable", () => {
    expect(stepFor(lastDays(31, "2026-03-31"))).toBe("hour");
    expect(stepFor(lastDays(32, "2026-03-31"))).toBe("day");
    expect(stepFor(lastDays(401, "2026-03-31"))).toBe("month");
  });
});
