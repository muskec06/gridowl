// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { PreferencesProvider } from "@/preferences";
import { HourGrid, readPaste, TENTHS } from "./HourGrid";

afterEach(cleanup);

const START = Array.from({ length: 24 }, () => "10");
const bad = vi.fn<() => void>();

function Editor() {
  const [values, setValues] = useState(START);
  return (
    <HourGrid
      caption="Offer"
      header="Lots"
      values={values}
      onChange={setValues}
      onBadPaste={bad}
      changed={values.map((value) => value !== "10")}
      marked={new Map([[2, "far"]])}
      columns={[]}
    />
  );
}
const cells = () => screen.getAllByRole<HTMLInputElement>("textbox");
const paste = (row: number, text: string) =>
  fireEvent.paste(cells()[row]!, { clipboardData: { getData: () => text } });

it("reads the first column of a range", () => {
  expect(readPaste("12\t7\r\n013\tx\r\n")).toEqual(["12", "13"]);
  expect(readPaste("12\n1,5")).toBeNull();
  expect(readPaste("12\n\n13")).toBeNull();
  expect(readPaste("-3")).toBeNull();
  expect(readPaste("1,5\n2.0\n3", TENTHS)?.map(TENTHS.read)).toEqual([1.5, 2, 3]);
  expect(readPaste("1,55", TENTHS)).toBeNull();
});

it("moves with the keyboard and takes a pasted range", () => {
  render(<Editor />, { wrapper: PreferencesProvider });
  cells()[0]!.focus();
  fireEvent.keyDown(cells()[0]!, { key: "ArrowDown" });
  expect(document.activeElement).toBe(cells()[1]);
  fireEvent.keyDown(cells()[1]!, { key: "Enter" });
  fireEvent.keyDown(cells()[2]!, { key: "ArrowUp" });
  expect(document.activeElement).toBe(cells()[1]);

  paste(22, "20\n30\n");
  expect(cells().map((cell) => cell.value)).toEqual([...START.slice(2), "20", "30"]);
  expect(screen.getByText("270")).toBeTruthy();

  paste(23, "1\n2"); // one hour too many: nothing is taken over
  paste(0, "1,5");
  expect(bad).toHaveBeenCalledTimes(2);
  expect(cells()[23]!.value).toBe("30");
  expect(cells()[0]!.value).toBe("10");
});
