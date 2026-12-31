# UI plan

Grep the section you need.

## Principles

1. **Operations first.** The home page is "Today": what must be done before
   which deadline, and whether each step of the daily loop is done.
2. **State is always visible.** Connector health in the top bar; every
   record shows sent / waiting / rejected; every number shows its source
   (measured, filled, forecast, manual).
3. **Dense data, calm screen.** Hourly tables with sticky headers, keyboard
   navigation and tabular numerals; charts open full screen and drill to the
   table beneath.
4. **Shareable views.** Filters and dates live in the URL; every table
   exports to Excel.
5. **One design system.** Components are written once and reused; a page
   never styles a table or a button by hand.

## Visual language

- Light and dark theme from the same tokens; dark is the default on the
  operations pages.
- Neutral slate surfaces, one accent (teal), semantic colours only for
  status: green done, amber waiting/near deadline, red failed/overdue,
  blue informational. Module accents are not used.
- Type: Inter for UI, tabular numerals for all figures; sizes 12/14/16/20/28.
- 4 px spacing grid, 8 px radius, hairline borders instead of shadows.
- Icons: one outline set (Lucide). No decorative illustrations.
- Motion: 150 ms transitions on state change only.
- Tokens live in `frontend/src/design/tokens.css`; Tailwind reads them.

## Shell

- Left sidebar (collapsible) in three groups: daily work (Today, Meters,
  Forecast, Offers, Generation), market and results (Market, Imbalance,
  Comparison, Settlement, Monthly report, Invoices and collateral), administration
  (Jobs, Settings).
- Top bar: organization switcher, delivery-day picker (today / tomorrow /
  date), connector health dots, notifications, language, theme, user.
- Below 768 px: the menu behind a button (`shell/PhoneMenu.tsx`), only the day,
  notifications and user in the top bar, tables scroll inside their card, no
  page wider than the screen, buttons and fields 44 px (`h-thumb`); an offer's
  checks stand above its hours. `e2e/phone.ts` measures both. Installable
  (`public/manifest.webmanifest`); nothing works offline.
- Command palette (Ctrl+K) for navigation and "go to day".
- Sending to a market or to TPYS: a wide drawer shows what goes out next to what the system holds, every obstacle in words, and asks to type the net total (`components/SendConfirm.tsx`); outcome, person and transaction id stay on the page.

## Components (built once in phase 0–1)

DataTable (sort, filter chips, column picker, pagination, export),
HourGrid (24 × N editable grid with paste, totals, diff colouring),
TimeSeriesChart (ECharts wrapper: zoom, compare, annotations),
StatCard, StatusBadge, DeadlineChip (counts down to a cut-off),
HeatStrip (24 cells or days × hours), Drawer, Dialog, Toast, EmptyState,
ErrorState, Skeleton, DateRangePicker, FileDrop,
DateField (a day in the language of the app, never a browser date input; day
before month; calendar with holidays), Signed (a number without its sign and
the word for it: to pay, to receive, short, over, in your favour, against
you). Exported files keep the sign and say in the heading what it means.

## Pages

| Page | Content | Phase |
| --- | --- | --- |
| Today | checklist of the loop for the selected delivery day: meter data complete → forecast issued → offer prepared → offer sent → KGÜP sent, each with status and deadline; yesterday's forecast error and imbalance cards | 3 |
| Meters | list with last reading and quality; detail with hourly chart and table; reading-rate heat map (meters × days); import drawer | 1 |
| Forecast | forecast vs actual chart with weather overlay; error by hour and by day; model versions; backtest summary; "re-issue" action | 2 |
| Offers | HourGrid in lots and MWh, forecast overlay, version list and diff, validation messages, export buttons | 3 |
| Generation | plant cards (today, month), generation chart, availability and maintenance | 4 |
| Market | PTF, SMF, system direction strip | 4 |
| Imbalance | cost, shortage and surplus of the month up to a day; its hours, traded against measured; each day and what it is based on | 7 |
| Comparison | the offer really given and gridowl's against the same readings and prices, per day and month; the days that differ most; entering by hand or workbook | 9 |
| Monthly report | energy, day-ahead and imbalance amounts of a month per participant and unit, beside the settlement; why numbers are provisional; Excel | 7 |
| Invoices and collateral | what is to pay and when, items of an invoice, collateral required and posted | 7 |
| Welcome | an invited person chooses the password | 8 |
| Second factor | in the place of the app when the organization requires it and the person has none; else in the account drawer | 9 |
| Settings > Audit log | who changed what and when, old and new values, filter by person, record and days | 8 |
| Settings > System | for the admins of the installation: parts, disk, newest data, organizations (counts only), backups | 8 |
| Settlement | approved energy (EPYS) beside the own readings, by month and meter; the hours of one meter | 7 |
| Jobs | schedules, last runs, logs, manual trigger | 1 |
| Settings | organizations, users, connectors and secrets, field devices, holidays, parameters | 0– |

## Definition of done for a page

- Loading, empty and error states exist.
- Works at 1280 px and 1920 px; tables scroll inside their card.
- TR and EN strings; numbers formatted by locale (1.234,56).
- Keyboard: tab order sensible, Esc closes overlays, grid cells navigable.
- One Playwright screenshot test in both themes, checked in the step.
- Contrast at least WCAG AA for text and status colours.
