// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, it } from "vitest";
import type { Bucket } from "@/api/readings";
import { arrivedSpan, qualityOf, stepOf } from "./quality";

const make = (change: Partial<Bucket>): Bucket => ({
    start: "",
    expected: 24,
    present: 24,
    estimated: 0,
    filled: 0,
    field: 0,
    complete: false,
    consumption_mwh: 1,
    generation_mwh: 0,
    ...change,
  });
const bucket = (change: Partial<Bucket>) => qualityOf(make(change));

it("names a bucket after its weakest hours", () => {
  expect(bucket({})).toBe("measured");
  expect(bucket({ estimated: 1 })).toBe("estimated");
  expect(bucket({ estimated: 1, filled: 1 })).toBe("partial");
  expect(bucket({ filled: 24 })).toBe("filled");
  expect(bucket({ filled: 24, field: 24 })).toBe("field");
  expect(bucket({ filled: 24, field: 20 })).toBe("filled");
  expect(bucket({ present: 23 })).toBe("partial");
  expect(bucket({ present: 0 })).toBe("missing");
});

it("cuts the empty ends off and keeps inner gaps", () => {
  const row = [0, 1, 0, 1, 0].map((present) => make({ present }));
  expect(arrivedSpan(row).map((b) => b.present)).toEqual([1, 0, 1]);
  expect(arrivedSpan(row.slice(0, 1))).toEqual([]);
});

it("reads the step from the distance of the buckets", () => {
  const steps = ["2026-02-28T22:00Z", "2026-03-01T21:00Z", "2026-03-31T21:00Z"].map((second) =>
    stepOf([make({ start: "2026-02-28T21:00Z" }), make({ start: second })]),
  );
  expect(steps).toEqual(["hour", "day", "month"]);
});
