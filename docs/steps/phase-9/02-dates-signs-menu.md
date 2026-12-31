# 02 — Dates, signs and menu

**Goal:** Nobody reads 3 January as 1 March, and a sum says whether it is paid or received.
Read: docs/ui.md (Shell, Components), `shell/DayPicker.tsx`, `components/DateRangePicker.tsx`, `components/RecordForm.tsx`.

**To do**
- Own date field for all three: shows and accepts the day in the language of the app (03.01.2027), calendar with keyboard, today and holidays marked.
- Imbalance, monthly report and payments: positive amounts with the word paid or received; consumption is positive in tables as in charts. Files keep signs and say so in the header.
- Side menu in three groups: daily work, market and results, administration.
- "Until the first offer" folds to one line and stays folded; unclear texts of the monthly report; a past day without an offer leads to the nearest one; plants without data say it in one sentence; a connection in trouble is named in the top bar.

**Done when:** check clean; tests; screenshots in both themes; pushed.

**Out of scope:** new pages.
