# Monthly meter Excel export (consumption meters)

The consumption meters' OSOS portal has no web-service access yet. The owner
downloads one workbook per meter per month; gridowl imports them.

- File name pattern: `OSF_<MonthName>_<Year>_<meter id>.xlsx`.
- Sheet columns: `Time` ("00-01" … "23-00"), `Date` (day of month, 1–31),
  `Consumption` (kWh for the hour), `Generation`. Turkish headers
  (`Saat`, `Tarih`, `Tüketim`) also occur.
- The month and year come from the file name, not from the sheet.
- Hours not yet read are 0 at the end of the month; a 0 inside the read
  range of one meter while others have data means "not arrived yet".
- Import is idempotent: re-importing a month replaces `filled` and older
  versions of the same hours and keeps history.
- Portfolio total = sum over meters / 1000 (MWh).

Web-service access for this portal is a later connector; the import stays
as the fallback.
