// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Mean } from "@/api/market";

/** Plain mean over the values that are out. */
export function mean(values: (number | null)[]): Mean {
  const known = values.filter((value) => value !== null);
  if (!known.length) return { value: null, hours: 0 };
  return { value: known.reduce((sum, value) => sum + value, 0) / known.length, hours: known.length };
}
