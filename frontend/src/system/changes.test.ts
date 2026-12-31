// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, it } from "vitest";
import { changes } from "./changes";

it("sets the old and the new value of every field side by side", () => {
  expect(changes({ name: "A", active: true }, { name: "B", hours: [1, 2] })).toEqual([
    { field: "name", before: "A", after: "B" },
    { field: "active", before: "true", after: "–" },
    { field: "hours", before: "–", after: "[1,2]" },
  ]);
  expect(changes(null, null)).toEqual([]);
});
