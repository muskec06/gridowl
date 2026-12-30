// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PreferencesProvider } from "@/preferences";
import { ErrorState } from "./ErrorState";
import { ToastProvider, useToast } from "./Toast";

beforeEach(() => localStorage.clear());
afterEach(cleanup);

describe("ErrorState", () => {
  it("explains in Turkish by default and offers a retry", () => {
    const retry = vi.fn<() => void>();
    render(<ErrorState onRetry={retry} />, { wrapper: PreferencesProvider });
    expect(screen.getByRole("alert").textContent).toContain("Yüklenemedi");
    fireEvent.click(screen.getByRole("button", { name: "Yeniden dene" }));
    expect(retry).toHaveBeenCalledOnce();
  });

  it("follows the stored language", () => {
    localStorage.setItem("gridowl.locale", "en");
    render(<ErrorState />, { wrapper: PreferencesProvider });
    expect(screen.getByRole("alert").textContent).toContain("could not be loaded");
  });
});

function Trigger() {
  const toast = useToast();
  return <button onClick={() => toast("fail", "Import failed")}>go</button>;
}

describe("Toast", () => {
  it("shows a failure until it is dismissed", () => {
    vi.useFakeTimers();
    render(
      <PreferencesProvider>
        <ToastProvider>
          <Trigger />
        </ToastProvider>
      </PreferencesProvider>,
    );
    fireEvent.click(screen.getByText("go"));
    vi.advanceTimersByTime(60_000);
    expect(screen.queryByText("Import failed")).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Kapat" }));
    expect(screen.queryByText("Import failed")).toBeNull();
    vi.useRealTimers();
  });
});
