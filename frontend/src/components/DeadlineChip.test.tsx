// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { PreferencesProvider } from "@/preferences";
import { DeadlineChip } from "./DeadlineChip";

const DUE = "2026-03-10T09:00:00Z";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

it.each([
  ["2026-03-09T08:00:00Z", "10.03.2026 12:00", "text-info"], // more than a day: the date
  ["2026-03-10T06:55:00Z", "2 sa 5 dk kaldı", "text-info"],
  ["2026-03-10T07:59:59Z", "1 sa 1 dk kaldı", "text-info"],
  ["2026-03-10T08:00:00Z", "1 sa 0 dk kaldı", "text-wait"],
  ["2026-03-10T08:59:30Z", "1 dk kaldı", "text-wait"],
  ["2026-03-10T09:00:00Z", "0 dk gecikti", "text-fail"],
  ["2026-03-10T10:30:00Z", "1 sa 30 dk gecikti", "text-fail"],
  ["2026-03-12T09:00:00Z", "Süresi geçti", "text-fail"],
])("at %s says %s", (now, text, colour) => {
  vi.useFakeTimers({ now: new Date(now) });
  render(<DeadlineChip due={DUE} />, { wrapper: PreferencesProvider });
  expect(screen.getByText(text).className).toContain(colour);
});

it("moves on by itself", () => {
  vi.useFakeTimers({ now: new Date("2026-03-10T08:58:00Z") });
  render(<DeadlineChip due={DUE} />, { wrapper: PreferencesProvider });
  act(() => vi.advanceTimersByTime(60_000));
  expect(screen.getByText("1 dk kaldı")).toBeTruthy();
});
