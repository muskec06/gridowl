// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Outage } from "@/api/generation";

export type OutageState = "running" | "coming" | "past" | "withdrawn";

export function stateOf(outage: Outage, now: number): OutageState {
  if (outage.withdrawn) return "withdrawn";
  if (Date.parse(outage.start_at) > now) return "coming";
  return outage.end_at === null || Date.parse(outage.end_at) > now ? "running" : "past";
}

const ORDER: OutageState[] = ["running", "coming", "past", "withdrawn"];

/** What is going on first, then the next ones, then the past from its newest record. */
export function sortOutages(outages: Outage[], now: number): Outage[] {
  return outages.toSorted((a, b) => {
    const state = stateOf(a, now);
    const other = stateOf(b, now);
    if (state !== other) return ORDER.indexOf(state) - ORDER.indexOf(other);
    const time = Date.parse(a.start_at) - Date.parse(b.start_at);
    return state === "coming" ? time : -time;
  });
}

/** The running outage that leaves a plant the least power. */
export function lowestNow(outages: Outage[], plantId: number, now: number): Outage | undefined {
  return outages
    .filter((outage) => outage.plant_id === plantId && stateOf(outage, now) === "running")
    .toSorted((a, b) => a.available_mw - b.available_mw)[0];
}
