// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { expect, it } from "vitest";
import type { Invoice } from "@/api/payments";
import { debts, stateOf } from "./state";

const INVOICE: Invoice = {
  id: 1,
  party_id: 1,
  number: "1",
  period: "2026-03-01",
  version: "2026-03-01",
  issued_on: "2026-04-08",
  due_on: "2026-04-16",
  paid: false,
  total: -12,
  items: [],
};

it("says how an invoice stands", () => {
  expect(stateOf(INVOICE, "2026-04-12")).toBe("open");
  expect(stateOf(INVOICE, "2026-04-13")).toBe("soon");
  expect(stateOf(INVOICE, "2026-04-16")).toBe("soon");
  expect(stateOf(INVOICE, "2026-04-17")).toBe("late");
  expect(stateOf({ ...INVOICE, paid: true }, "2026-04-17")).toBe("paid");
  expect(stateOf({ ...INVOICE, total: 5 }, "2026-04-17")).toBe("receivable");
});

it("takes unpaid debts only, the first due first", () => {
  const rows = [
    INVOICE,
    { ...INVOICE, id: 2, due_on: "2026-04-10" },
    { ...INVOICE, id: 3, paid: true },
    { ...INVOICE, id: 4, total: 1 },
  ];
  expect(debts(rows).map((row) => row.id)).toEqual([2, 1]);
});
