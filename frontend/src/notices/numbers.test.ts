// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, it } from "vitest";
import { decimals, totalOf } from "./numbers";

it("adds a day without rounding dust", () => {
  expect(totalOf(Array(24).fill(0.1))).toBe(2.4);
  expect(totalOf(Array(24).fill(-4.2))).toBe(-100.8);
  expect(Object.is(totalOf([-0, -0]), 0)).toBe(true);
});

it("shows the decimals that are needed", () => {
  expect(decimals([[1, 2], []])).toBe(1);
  expect(decimals([[1.2], [6.35]])).toBe(2);
  expect(decimals([[1.2], [0.125]])).toBe(3);
});
