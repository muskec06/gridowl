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

## Workbooks of other portals
`connectors/meter_layout.py`, `metering/imports.py`. When nobody knows the layout, a person describes
it once (*Meters > Import Excel > Describe*) and gives it a name; `import_layout` keeps it.
- A file is recognized by the headings of the described columns, also when the portal moved them. The
  file name decides only for the built-in layout above. When two layouts fit, the newest is taken.
- Day and time: one column or two, Excel dates or text (day before month, or year first); the time is
  the beginning, the end or the number of the period. A range (`00:00-01:00`) says it itself.
- Quarter hours are added up. An hour lacking a quarter or a value is not stored: the usual filling
  stands in and the next file replaces it.
- An empty cell is no reading; a written 0 is one, unless the layout says that a 0 at the end means
  "not read yet". Values are multiplied by the multiplier of the meter, as above.
- The meter: a column, the file name, or a person says it at each import.
- Not read: one row per day with a column per hour, `.xls`, CSV.

Web-service access for the first portal is a later connector; the import stays
as the fallback.
