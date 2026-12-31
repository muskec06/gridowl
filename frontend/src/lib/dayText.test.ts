// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { describe, expect, it } from "vitest";
import { addMonths, monthGrid, parseClock, parseDay, step } from "./dayText";

describe("days that are typed", () => {
  it.each([
    ["03.01.2027", "2027-01-03"],
    ["3.1.2027", "2027-01-03"],
    ["3/1/2027", "2027-01-03"],
    ["03012027", "2027-01-03"],
    [" 2027-01-03 ", "2027-01-03"],
    ["29.02.2028", "2028-02-29"],
    ["29.02.2027", null],
    ["01.13.2027", null], // never month first
    ["3.1.202", null],
    ["3.1.27", null],
    ["01.01.0202", null],
    ["", null],
  ])("%s → %s", (text, day) => expect(parseDay(text)).toBe(day));

  it.each([
    ["9:30", "09:30"],
    ["09.30", "09:30"],
    ["2359", "23:59"],
    ["24:00", null],
    ["9", null],
  ])("the time %s → %s", (text, time) => expect(parseClock(text)).toBe(time));
});

const fromFriday = (key: string) => step(key, "2027-01-01");

describe("calendar", () => {
  it("shows whole weeks from Monday", () => {
    const days = monthGrid("2027-01-15");
    expect([days[0], days.at(-1), days.length]).toEqual(["2026-12-28", "2027-01-31", 35]);
  });

  it("keeps to the month when months differ in length", () => {
    expect(addMonths("2027-01-31", 1)).toBe("2027-02-28");
    expect(addMonths("2027-01-31", -1)).toBe("2026-12-31");
  });

  it("goes by keys", () => {
    expect(["ArrowLeft", "ArrowDown", "Home", "End", "PageUp", "x"].map(fromFriday)).toEqual([
      "2026-12-31",
      "2027-01-08",
      "2026-12-28",
      "2027-01-03",
      "2026-12-01",
      null,
    ]);
  });
});
