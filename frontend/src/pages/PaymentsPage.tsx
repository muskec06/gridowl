// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { ListChecks, Receipt, Settings } from "lucide-react";
import { Link, useSearchParams } from "react-router";
import { type Collateral, type Payments, usePayments } from "@/api/payments";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { StatCard } from "@/components/StatCard";
import { StatusBadge } from "@/components/StatusBadge";
import { formatDate, formatDateTime, formatNumber } from "@/lib/format";
import { InvoiceItems } from "@/payments/InvoiceItems";
import { InvoiceTable } from "@/payments/InvoiceTable";
import { debts } from "@/payments/state";
import { usePreferences } from "@/preferences";
import { Card, Page } from "@/shell/Page";

function CollateralCard({ row, name }: { row: Collateral; name: string }) {
  const { t, locale } = usePreferences();
  const short = row.missing > 0.005;
  const share = row.required > 0 ? Math.min(100, (row.posted / row.required) * 100) : 100;
  const line = (label: string, value: number) => (
    <div className="flex justify-between gap-4">
      <dt className="text-muted">{label}</dt>
      <dd className="tabular-nums">{`${formatNumber(value, locale)} TRY`}</dd>
    </div>
  );
  return (
    <Card>
      <h2 className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3 font-medium">
        {`${t("payments.collateral")} · ${name}`}
        <StatusBadge status={short ? "fail" : "ok"}>
          {t(short ? "payments.short" : "payments.enough")}
        </StatusBadge>
      </h2>
      <div className="space-y-3 p-4">
        <div aria-hidden className="h-2 overflow-hidden rounded bg-raised">
          <div
            className={`h-full rounded ${short ? "bg-fail" : "bg-accent"}`}
            style={{ width: `${share}%` }}
          />
        </div>
        <dl className="max-w-md space-y-1">
          {line(t("payments.required"), row.required)}
          {line(t("payments.posted"), row.posted)}
          {short && line(t("payments.missing"), row.missing)}
        </dl>
        {short && row.complete_by && (
          <p className="text-fail">
            {t("payments.completeBy", { at: formatDateTime(row.complete_by, locale) })}
          </p>
        )}
        <p className="text-xs text-muted">
          {t("payments.checkedAt", { at: formatDateTime(row.checked_at, locale) })}
        </p>
      </div>
    </Card>
  );
}

function Content({ data }: { data: Payments }) {
  const { t, locale } = usePreferences();
  const [params, setParams] = useSearchParams();
  const open = debts(data.invoices);
  const next = open[0];
  const picked = data.invoices.find((row) => String(row.id) === params.get("invoice"));
  const pick = (id: number | null) =>
    setParams((current) => {
      if (id) current.set("invoice", String(id));
      else current.delete("invoice");
      return current;
    });
  const total = open.reduce((sum, row) => sum - row.total, 0);
  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label={t("payments.toPay")}
          value={formatNumber(total, locale)}
          unit="TRY"
          note={t("payments.toPayNote", { count: open.length })}
        />
        <StatCard
          label={t("payments.nextDue")}
          value={next ? formatDate(next.due_on, locale) : "–"}
          note={next ? `${formatNumber(-next.total, locale)} TRY` : t("payments.noDebt")}
        />
        <StatCard
          label={t("payments.missing")}
          value={formatNumber(
            data.collateral.reduce((sum, row) => sum + row.missing, 0),
            locale,
          )}
          unit="TRY"
          note={t("payments.collateral")}
        />
      </div>
      {data.collateral.map((row) => (
        <CollateralCard key={row.party_id} row={row} name={data.parties[row.party_id] ?? ""} />
      ))}
      <Card>
        <InvoiceTable rows={data.invoices} parties={data.parties} onPick={pick} />
      </Card>
      <p className="text-xs text-muted">{t("payments.limits")}</p>
      {picked && <InvoiceItems invoice={picked} onClose={() => pick(null)} />}
    </div>
  );
}

export function PaymentsPage() {
  const { t } = usePreferences();
  const query = usePayments();
  let content = <SkeletonRows rows={8} />;
  if (query.isError) content = <ErrorState onRetry={() => void query.refetch()} />;
  else if (query.data) {
    const { connected, invoices, collateral } = query.data;
    if (invoices.length > 0 || collateral.length > 0) {
      return (
        <Page title={t("nav.payments")}>
          <Content data={query.data} />
        </Page>
      );
    }
    content = (
      <EmptyState
        icon={Receipt}
        title={t(connected ? "payments.none" : "settle.notConnected")}
        text={t(connected ? "payments.noneHint" : "payments.notConnectedHint")}
        action={
          <Link
            to={connected ? "/jobs" : "/settings"}
            className="inline-flex items-center gap-1.5 text-accent hover:underline"
          >
            {connected ? <ListChecks size={16} aria-hidden /> : <Settings size={16} aria-hidden />}
            {t(connected ? "nav.jobs" : "nav.settings")}
          </Link>
        }
      />
    );
  }
  return (
    <Page title={t("nav.payments")}>
      <Card>{content}</Card>
    </Page>
  );
}
