// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { describe, expect, it } from "vitest";
import { addDays, isDay, marketToday } from "./day";
import { formatDateTime, formatDay, formatNumber, formatPeriod } from "./format";

describe("format", () => {
  it("formats numbers by locale", () => {
    expect(formatNumber(1234.56, "tr")).toBe("1.234,56");
    expect(formatNumber(1234.56, "en")).toBe("1,234.56");
    expect(formatNumber(12.34, "tr", 1)).toBe("12,3");
    expect(formatNumber(null, "tr")).toBe("–");
    expect(formatNumber(Number.NaN, "en")).toBe("–");
  });

  it("shows instants in Türkiye time", () => {
    expect(formatDateTime("2026-12-31T22:30:00Z", "tr")).toBe("01.01.2027 01:30");
  });

  it("formats calendar days without shifting them", () => {
    expect(formatDay("2026-12-31", "tr")).toBe("31 Aralık 2026 Perşembe");
  });

  it("names periods by their hours", () => {
    expect(formatPeriod(1)).toBe("00:00–01:00");
    expect(formatPeriod(24)).toBe("23:00–24:00");
  });
});

describe("day", () => {
  it("takes the market day from Türkiye, not from UTC", () => {
    expect(marketToday(new Date("2026-12-30T21:30:00Z"))).toBe("2026-12-31");
  });

  it("adds days over month and year ends", () => {
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDays("2028-03-01", -1)).toBe("2028-02-29");
  });

  it("rejects malformed and impossible days", () => {
    expect(isDay("2026-02-28")).toBe(true);
    expect(isDay("2026-02-30")).toBe(false);
    expect(isDay("tomorrow")).toBe(false);
    expect(isDay(null)).toBe(false);
  });
});
