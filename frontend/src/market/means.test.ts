// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, test } from "vitest";
import { mean } from "./means";

test("the mean counts only the hours that are out", () => {
  expect(mean([10, null, 20])).toEqual({ value: 15, hours: 2 });
  expect(mean([0])).toEqual({ value: 0, hours: 1 });
  expect(mean([null])).toEqual({ value: null, hours: 0 });
});
