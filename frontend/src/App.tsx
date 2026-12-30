// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { Route, Routes } from "react-router";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { PlaceholderPage } from "@/pages/PlaceholderPage";
import { PAGES } from "@/shell/nav";
import { Shell } from "@/shell/Shell";

export function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        {PAGES.map((page) => (
          <Route key={page.key} path={page.path} element={<PlaceholderPage page={page} />} />
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
