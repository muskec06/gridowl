// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Invoice } from "@/api/payments";
import { addDays } from "@/lib/day";

export type InvoiceState = "paid" | "receivable" | "late" | "soon" | "open";

/** As the notifications have it: soon is three days before. */
export function stateOf(invoice: Invoice, today: string): InvoiceState {
  if (invoice.paid) return "paid";
  if (invoice.total >= 0) return "receivable";
  if (invoice.due_on < today) return "late";
  return invoice.due_on <= addDays(today, 3) ? "soon" : "open";
}

/** Unpaid debts, the first due first. */
export const debts = (invoices: Invoice[]): Invoice[] =>
  invoices
    .filter((row) => !row.paid && row.total < 0)
    .toSorted((a, b) => a.due_on.localeCompare(b.due_on));
