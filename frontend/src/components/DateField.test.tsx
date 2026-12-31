// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { PreferencesProvider } from "@/preferences";
import { DateField } from "./DateField";
import { RecordForm } from "./RecordForm";

beforeEach(() => localStorage.clear());
afterEach(cleanup);

function Field({ start }: { start: string }) {
  const [day, setDay] = useState(start);
  return (
    <>
      <DateField aria-label="day" value={day} onChange={setDay} />
      <output>{day}</output>
    </>
  );
}

const shown = () => screen.getByLabelText<HTMLInputElement>("day");
const type = (value: string) => fireEvent.change(shown(), { target: { value } });

it("reads and shows the day in the language of the app", () => {
  render(<Field start="2027-01-03" />, { wrapper: PreferencesProvider });
  expect(shown().value).toBe("03.01.2027");
  type("4.2.202");
  expect(screen.getByRole("status").textContent).toBe("2027-01-03");
  expect([shown().value, shown().validity.valid]).toEqual(["4.2.202", false]);
  type("4.2.2027");
  expect(screen.getByRole("status").textContent).toBe("2027-02-04");
  expect([shown().value, shown().validity.valid]).toEqual(["4.2.2027", true]);
  fireEvent.blur(shown());
  expect(shown().value).toBe("04.02.2027");
});

it("has the day before the month in English too", () => {
  localStorage.setItem("gridowl.locale", "en");
  render(<Field start="2027-01-03" />, { wrapper: PreferencesProvider });
  expect(shown().value).toBe("03/01/2027");
});

it("gives a form its days, moments and times", () => {
  const submit = vi.fn<(values: Record<string, unknown>) => void>();
  render(
    <RecordForm
      fields={[
        { name: "from", label: "From", type: "date" },
        { name: "to", label: "To", type: "date" },
        { name: "start", label: "Start", type: "datetime" },
        { name: "due", label: "Due", type: "time" },
      ]}
      initial={{ from: "2027-01-03", start: "2027-01-03T05:30:00Z", due: "09:00" }}
      pending={false}
      error={null}
      onSubmit={submit}
      onCancel={() => undefined}
    />,
    { wrapper: PreferencesProvider },
  );
  fireEvent.change(screen.getByLabelText("From"), { target: { value: "5.1.2027" } });
  fireEvent.change(screen.getByLabelText("Saat"), { target: { value: "9.15" } });
  fireEvent.change(screen.getByLabelText("Due"), { target: { value: "930" } });
  fireEvent.change(screen.getByLabelText("Due"), { target: { value: "0930" } });
  fireEvent.submit(screen.getByLabelText("From").closest("form")!);
  expect(submit).toHaveBeenCalledWith({
    from: "2027-01-05",
    to: null,
    start: "2027-01-03T06:15:00.000Z",
    due: "09:30",
  });
});
