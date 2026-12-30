// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it } from "vitest";
import { PreferencesProvider } from "@/preferences";
import { DataTable } from "./DataTable";
import { ToastProvider } from "./Toast";

afterEach(cleanup);

const ROWS = [{ id: 1 }];
const table = (name: string | undefined) => (
  <MemoryRouter>
    <PreferencesProvider>
      <ToastProvider>
        <DataTable
          name="t"
          rows={ROWS}
          columns={[{ id: "place", header: "Place", accessorFn: () => name }]}
          rowId={(row) => String(row.id)}
          empty={null}
        />
      </ToastProvider>
    </PreferencesProvider>
  </MemoryRouter>
);

it("shows a value that arrives after the rows", () => {
  const view = render(table(undefined));
  expect(screen.queryByText("Ankara")).toBeNull();
  view.rerender(table("Ankara"));
  expect(screen.getByText("Ankara")).toBeTruthy();
});
