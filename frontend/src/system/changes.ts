// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
type Values = Record<string, unknown> | null;

const text = (value: unknown): string =>
  value == null ? "–" : typeof value === "object" ? JSON.stringify(value) : String(value);

/** One row per field that is in either of the two, in the order they come. */
export function changes(before: Values, after: Values) {
  const fields = [...new Set([...Object.keys(before ?? {}), ...Object.keys(after ?? {})])];
  return fields.map((field) => ({
    field,
    before: text(before?.[field]),
    after: text(after?.[field]),
  }));
}
