// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { type ColumnDef } from "@tanstack/react-table";
import { History } from "lucide-react";
import { useState } from "react";
import { type AuditEntry, useAudit, useAuditFilters } from "@/api/audit";
import { Button } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { DateRangePicker } from "@/components/DateRangePicker";
import { Drawer } from "@/components/Drawer";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { SkeletonRows } from "@/components/Skeleton";
import { en, type MessageKey } from "@/i18n/en";
import { marketToday } from "@/lib/day";
import { formatDateTime } from "@/lib/format";
import { lastDays } from "@/lib/range";
import { type Translate, usePreferences } from "@/preferences";
import { Card } from "@/shell/Page";
import { changes } from "./changes";

const named = (t: Translate, group: "action" | "object", name: string) => {
  const key = `audit.${group}.${name}`;
  return key in en ? t(key as MessageKey) : name;
};
const about = (entry: AuditEntry) => {
  const name = entry.after?.name ?? entry.before?.name;
  return typeof name === "string" ? name : entry.object_id ? `#${entry.object_id}` : "";
};

function Entry({ entry, onClose }: { entry: AuditEntry; onClose: () => void }) {
  const { t, locale } = usePreferences();
  const rows = changes(entry.before, entry.after);
  return (
    <Drawer
      title={`${named(t, "action", entry.action)} · ${named(t, "object", entry.object_type)}`}
      width="wide"
      onClose={onClose}
    >
      <p className="px-4 py-3 text-muted">
        {`${formatDateTime(entry.at, locale)} · ${entry.person ?? t("audit.system")} · ${about(entry)}`}
      </p>
      {rows.length === 0 ? (
        <p className="border-t border-line px-4 py-3">{t("audit.noValues")}</p>
      ) : (
        <table className="w-full table-fixed border-t border-line">
          <thead className="text-left text-xs text-muted">
            <tr className="border-b border-line">
              {(["audit.field", "audit.before", "audit.after"] as const).map((key) => (
                <th key={key} className="px-4 py-2 font-medium">
                  {t(key)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.field} className="border-b border-line align-top">
                <td className="break-words px-4 py-2 font-mono text-xs">{row.field}</td>
                <td className="break-words px-4 py-2 text-muted">{row.before}</td>
                <td className="break-words px-4 py-2">{row.after}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Drawer>
  );
}

interface ChooseProps {
  label: string;
  value: string;
  options: [string, string][];
  onChange: (value: string) => void;
}

function Choose({ label, value, options, onChange }: ChooseProps) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className="h-8 rounded border border-line bg-surface px-2 max-md:h-thumb"
    >
      <option value="">{label}</option>
      {options.map(([id, name]) => (
        <option key={id} value={id}>
          {name}
        </option>
      ))}
    </select>
  );
}

export function AuditLog() {
  const { t, locale } = usePreferences();
  const [range, setRange] = useState(() => lastDays(30, marketToday()));
  const [person, setPerson] = useState("");
  const [objectType, setObjectType] = useState("");
  const [picked, setPicked] = useState<AuditEntry | null>(null);
  const filters = useAuditFilters().data;
  const query = useAudit({ first: range.from, last: range.to, person, objectType });
  const rows = query.data?.pages.flatMap((page) => page.entries);
  const columns: ColumnDef<AuditEntry, unknown>[] = [
    {
      id: "at",
      header: t("audit.at"),
      accessorKey: "at",
      cell: ({ row }) => formatDateTime(row.original.at, locale),
    },
    {
      id: "person",
      header: t("audit.person"),
      accessorFn: (row) => row.person ?? t("audit.system"),
    },
    {
      id: "action",
      header: t("audit.what"),
      accessorFn: (row) => named(t, "action", row.action),
      cell: ({ row, getValue }) => (
        <button
          type="button"
          className="text-left text-accent hover:underline"
          onClick={() => setPicked(row.original)}
        >
          {getValue() as string}
        </button>
      ),
    },
    {
      id: "object",
      header: t("audit.record"),
      accessorFn: (row) => named(t, "object", row.object_type),
    },
    { id: "name", header: t("md.name"), accessorFn: about },
  ];
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <DateRangePicker range={range} onChange={setRange} />
        <Choose
          label={t("audit.everyone")}
          value={person}
          options={(filters?.people ?? []).map(({ id, name }) => [String(id), name])}
          onChange={setPerson}
        />
        <Choose
          label={t("audit.everything")}
          value={objectType}
          options={(filters?.object_types ?? []).map((type) => [type, named(t, "object", type)])}
          onChange={setObjectType}
        />
      </div>
      <Card>
        {rows ? (
          <DataTable
            name="audit"
            rows={rows}
            columns={columns}
            rowId={(row) => String(row.id)}
            empty={<EmptyState icon={History} title={t("audit.none")} text={t("audit.noneHint")} />}
          />
        ) : query.isError ? (
          <ErrorState onRetry={() => void query.refetch()} />
        ) : (
          <SkeletonRows rows={10} />
        )}
        {query.hasNextPage && (
          <div className="border-t border-line p-3 text-center">
            <Button disabled={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>
              {t("audit.more")}
            </Button>
          </div>
        )}
      </Card>
      {picked && <Entry entry={picked} onClose={() => setPicked(null)} />}
    </div>
  );
}
