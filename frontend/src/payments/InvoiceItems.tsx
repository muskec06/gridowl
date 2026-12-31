// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Link } from "react-router";
import type { Invoice } from "@/api/payments";
import { Drawer } from "@/components/Drawer";
import { Signed } from "@/components/Signed";
import { formatDate, formatNumber } from "@/lib/format";
import { usePreferences } from "@/preferences";

const HEAD = "px-4 py-2 text-right font-medium";
const NUMBER = "px-4 py-2 text-right tabular-nums";

export function InvoiceItems({ invoice, onClose }: { invoice: Invoice; onClose: () => void }) {
  const { t, locale } = usePreferences();
  const sum = (value: (item: Invoice["items"][number]) => number) =>
    invoice.items.reduce((total, item) => total + value(item), 0);
  // net and VAT have the sign of their total, which has the word
  const plain = (value: number) => formatNumber(Math.abs(value), locale);
  return (
    <Drawer title={invoice.number} width="wide" onClose={onClose}>
      <p className="px-4 py-3 text-muted">
        {t("payments.dates", {
          issued: formatDate(invoice.issued_on, locale),
          due: formatDate(invoice.due_on, locale),
        })}
      </p>
      <table className="w-full border-t border-line">
        <thead className="text-xs text-muted">
          <tr className="border-b border-line">
            <th className="px-4 py-2 text-left font-medium">{t("report.item")}</th>
            <th className={HEAD}>{t("payments.net")}</th>
            <th className={HEAD}>{t("payments.vat")}</th>
            <th className={HEAD}>{t("payments.total")}</th>
          </tr>
        </thead>
        <tbody>
          {invoice.items.map((item) => (
            <tr key={item.code} className="border-b border-line">
              <td className="px-4 py-2">{item.name}</td>
              <td className={NUMBER}>{plain(item.amount)}</td>
              <td className={NUMBER}>{plain(item.vat)}</td>
              <td className={NUMBER}><Signed value={item.amount + item.vat} /></td>
            </tr>
          ))}
          <tr className="font-medium">
            <td className="px-4 py-2">{t("report.result")}</td>
            <td className={NUMBER}>{plain(sum((item) => item.amount))}</td>
            <td className={NUMBER}>{plain(sum((item) => item.vat))}</td>
            <td className={NUMBER}><Signed value={sum((item) => item.amount + item.vat)} /></td>
          </tr>
        </tbody>
      </table>
      <p className="px-4 py-3">
        <Link
          className="text-accent hover:underline"
          to={`/report?month=${invoice.period}&party=${invoice.party_id}`}
        >
          {t("payments.seeReport")}
        </Link>
      </p>
    </Drawer>
  );
}
