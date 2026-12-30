# 03 — Frontend skeleton

**Goal:** The app shell in the gridowl design system, building and tested.

Read docs/ui.md sections "Visual language", "Shell" and "Definition of done for a page" (grep, not the whole file).

**To do**
- `frontend/`: Vite + React + TypeScript (strict), Tailwind reading `src/design/tokens.css` (light + dark), Inter, Lucide.
- Shell: collapsible sidebar with the menu from docs/ui.md, top bar (organization switcher placeholder, delivery-day picker, connector health dots placeholder, language, theme, user menu), routed empty pages with EmptyState.
- i18n with TR and EN resource files; number/date formatting helpers (Europe/Istanbul).
- Components: Button, StatusBadge, StatCard, EmptyState, ErrorState, Skeleton, Toast.
- API client with TanStack Query; the shell shows backend version from `/api/health`.
- vitest for helpers and one component; Playwright smoke: shell renders in both themes, screenshot saved under `out/`.
- Extend setup.sh, check.sh (eslint, tsc, vitest, build) and CI.

**Done when:** check clean; one screenshot of each theme looked at and judged against docs/ui.md; pushed.

**Out of scope:** real pages, DataTable, HourGrid, charts, login.
