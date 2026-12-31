// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useQuery } from "@tanstack/react-query";
import { api } from "./client";

export interface InvoiceItem {
  code: string;
  name: string;
  amount: number;
  vat: number;
}

/** TRY; to receive is positive. */
export interface Invoice {
  id: number;
  party_id: number;
  number: string;
  /** First day of the month. */
  period: string;
  /** After the period: a correction. */
  version: string;
  issued_on: string;
  due_on: string;
  paid: boolean;
  total: number;
  items: InvoiceItem[];
}

export interface Collateral {
  party_id: number;
  required: number;
  posted: number;
  missing: number;
  complete_by: string | null;
  since: string;
  checked_at: string;
}

export interface Payments {
  connected: boolean;
  parties: Record<string, string>;
  invoices: Invoice[];
  collateral: Collateral[];
}

export const usePayments = () =>
  useQuery({
    queryKey: ["payments"],
    queryFn: () => api<Payments>("/settlement/payments"),
  });
