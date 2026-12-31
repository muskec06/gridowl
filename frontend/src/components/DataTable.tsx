// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import {
  type ColumnDef,
  getCoreRowModel,
  getFilteredRowModel,
  getSortedRowModel,
  type RowData,
  type SortingState,
  useReactTable,
  type VisibilityState,
} from "@tanstack/react-table";
import { ArrowDown, ArrowUp, Columns3, Download, SearchX, Search } from "lucide-react";
import { type ReactNode, useState } from "react";
import { useSearchParams } from "react-router";
import { download } from "@/api/client";
import { usePreferences } from "@/preferences";
import { Button } from "./Button";
import { EmptyState } from "./EmptyState";
import { INPUT_CLASS } from "./Field";
import { Menu } from "./Menu";
import { useToast } from "./Toast";

declare module "@tanstack/react-table" {
  // eslint-disable-next-line typescript/no-unused-vars
  interface ColumnMeta<TData extends RowData, TValue> {
    numeric?: boolean;
    /** Not shown until picked in the column menu. */
    hidden?: boolean;
    /** Buttons of a row: no heading, not exported, always shown. */
    action?: boolean;
    /** What the sign means, for the exported file, where the page says it in words. */
    sign?: string;
  }
}

interface DataTableProps<T> {
  /** Name in the address (filter and sort) and of exported files. */
  name: string;
  rows: T[];
  // each column has its own value type
  // eslint-disable-next-line typescript/no-explicit-any
  columns: ColumnDef<T, any>[];
  rowId: (row: T) => string;
  /** Shown when there are no rows at all; a filter without a match has its own message. */
  empty: ReactNode;
  /** Without it: no filter, column picker or export, for short tables in panels. */
  toolbar?: boolean;
}

/** The one table of the app: sort, text filter, column picker, Excel export. */
export function DataTable<T>(props: DataTableProps<T>) {
  const { name, rows, columns, rowId, empty, toolbar = true } = props;
  const { t, locale } = usePreferences();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const [visibility, setVisibility] = useState<VisibilityState>(() =>
    Object.fromEntries(columns.filter((c) => c.meta?.hidden).map((c) => [c.id, false])),
  );

  const filterKey = `${name}.q`;
  const sortKey = `${name}.sort`;
  const filter = params.get(filterKey) ?? "";
  const sort = params.get(sortKey);
  const sorting: SortingState = sort
    ? [{ id: sort.replace(/^-/, ""), desc: sort.startsWith("-") }]
    : [];
  const setParam = (key: string, value: string) =>
    setParams(
      (current) => {
        if (value) current.set(key, value);
        else current.delete(key);
        return current;
      },
      { replace: true },
    );

  const table = useReactTable({
    // a new array each time: the table keeps a row's values as long as the array is the same, and
    // columns also read names and states that arrive after the rows
    data: [...rows],
    columns,
    getRowId: rowId,
    state: { sorting, globalFilter: filter, columnVisibility: visibility },
    onColumnVisibilityChange: setVisibility,
    onSortingChange: (next) => {
      const first = (typeof next === "function" ? next(sorting) : next)[0];
      setParam(sortKey, first ? `${first.desc ? "-" : ""}${first.id}` : "");
    },
    globalFilterFn: (row, columnId, value: string) =>
      String(row.getValue(columnId) ?? "")
        .toLocaleLowerCase(locale)
        .includes(value.toLocaleLowerCase(locale)),
    // columns are rebuilt on every render; an automatic reset would render forever
    autoResetAll: false,
    getColumnCanGlobalFilter: () => true,
    getCoreRowModel: getCoreRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  const heading = (id: string) => String(table.getColumn(id)?.columnDef.header ?? id);
  const dataColumns = table.getAllLeafColumns().filter((c) => !c.columnDef.meta?.action);
  const exported = () => {
    const visible = table.getVisibleLeafColumns().filter((c) => !c.columnDef.meta?.action);
    return {
      title: name,
      columns: visible.map((column) => {
        const sign = column.columnDef.meta?.sign;
        return sign ? `${heading(column.id)} (${sign})` : heading(column.id);
      }),
      rows: table
        .getRowModel()
        .rows.map((row) => visible.map((column) => row.getValue(column.id) ?? null)),
    };
  };
  const exportExcel = () =>
    download("/export/xlsx", `${name}.xlsx`, {
      method: "POST",
      body: JSON.stringify(exported()),
    }).catch(() => toast("fail", t("table.exportFailed")));

  if (rows.length === 0) return empty;
  const shown = table.getRowModel().rows;

  return (
    <div>
      {toolbar && (
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-2">
        <div className="relative w-64 max-md:w-40">
          <Search size={16} aria-hidden className="absolute left-2.5 top-2 max-md:top-3.5 text-muted" />
          <input
            type="search"
            aria-label={t("table.filter")}
            placeholder={t("table.filter")}
            value={filter}
            onChange={(event) => setParam(filterKey, event.target.value)}
            className={`${INPUT_CLASS} h-8 pl-8 max-md:h-thumb`}
          />
        </div>
        <span className="text-xs tabular-nums text-muted">
          {t("table.count", { shown: shown.length, all: rows.length })}
        </span>
        <div className="flex-1" />
        <Menu icon={Columns3} label={t("table.columns")}>
          {() =>
            dataColumns.map((column) => (
              <label
                key={column.id}
                className="flex cursor-pointer items-center gap-2 rounded px-3 py-1.5 hover:bg-raised"
              >
                <input
                  type="checkbox"
                  className="accent-accent"
                  checked={column.getIsVisible()}
                  onChange={column.getToggleVisibilityHandler()}
                />
                {heading(column.id)}
              </label>
            ))
          }
        </Menu>
        <Button icon={Download} onClick={() => void exportExcel()}>
          Excel
        </Button>
      </div>
      )}
      {shown.length === 0 ? (
        <EmptyState
          icon={SearchX}
          title={t("table.noMatch")}
          text={t("table.noMatchText")}
          action={<Button onClick={() => setParam(filterKey, "")}>{t("table.clear")}</Button>}
        />
      ) : (
        <div className="max-h-[70vh] overflow-auto">
          <table className="w-full text-left">
            <thead className="sticky top-0 z-10 bg-surface text-xs text-muted shadow-[inset_0_-1px_0_rgb(var(--line))]">
              {table.getHeaderGroups().map((group) => (
                <tr key={group.id}>
                  {group.headers.map(({ id, column }) => {
                    const sorted = column.getIsSorted();
                    const { numeric, action } = column.columnDef.meta ?? {};
                    if (action) {
                      return (
                        <td key={id}>
                          <span className="sr-only">{heading(column.id)}</span>
                        </td>
                      );
                    }
                    return (
                      <th
                        key={id}
                        scope="col"
                        aria-sort={
                          sorted ? (sorted === "asc" ? "ascending" : "descending") : undefined
                        }
                        className={`whitespace-nowrap px-3 py-2 first:pl-4 last:pr-4 font-medium ${numeric ? "text-right" : ""}`}
                      >
                        <button
                          type="button"
                          onClick={column.getToggleSortingHandler()}
                          className="inline-flex items-center gap-1 hover:text-ink"
                        >
                          {heading(column.id)}
                          {sorted === "asc" && <ArrowUp size={12} aria-hidden />}
                          {sorted === "desc" && <ArrowDown size={12} aria-hidden />}
                        </button>
                      </th>
                    );
                  })}
                </tr>
              ))}
            </thead>
            <tbody className="divide-y divide-line">
              {shown.map((row) => (
                <tr key={row.id} className="hover:bg-raised/50">
                  {row.getVisibleCells().map((cell) => (
                    <td
                      key={cell.id}
                      className={`whitespace-nowrap px-3 py-2 first:pl-4 last:pr-4 ${cell.column.columnDef.meta?.numeric ? "text-right tabular-nums" : ""}`}
                    >
                      {/* called, not rendered as a component: columns are rebuilt on every render,
                          and a new component type would remount the cell and lose its focus */}
                      {typeof cell.column.columnDef.cell === "function"
                        ? cell.column.columnDef.cell(cell.getContext())
                        : String(cell.getValue() ?? "–")}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
