// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, it } from "vitest";
import type { Bucket } from "@/api/readings";
import { qualityOf } from "./quality";

const bucket = (change: Partial<Bucket>) =>
  qualityOf({
    start: "",
    expected: 24,
    present: 24,
    estimated: 0,
    filled: 0,
    complete: false,
    consumption_mwh: 1,
    generation_mwh: 0,
    ...change,
  });

it("names a bucket after its weakest hours", () => {
  expect(bucket({})).toBe("measured");
  expect(bucket({ estimated: 1 })).toBe("estimated");
  expect(bucket({ estimated: 1, filled: 1 })).toBe("partial");
  expect(bucket({ filled: 24 })).toBe("filled");
  expect(bucket({ present: 23 })).toBe("partial");
  expect(bucket({ present: 0 })).toBe("missing");
});
