# gridowl

Daily operations desk for small electricity market participants in Türkiye:
meter data, consumption forecasting, day-ahead offers and schedule
notifications in one place.

gridowl serves two kinds of organization with the same modules:

- **Supplier with a consumption portfolio** — collect hourly meter data,
  forecast tomorrow's consumption, turn it into a day-ahead purchase offer
  and a consumption schedule, then measure the imbalance.
- **Generation plant owner** (hydro, solar) — collect generation meter data,
  plan, notify schedule and availability, follow settlement.

Status: early development. The first stages run against simulators of the
external systems; no real market credentials are needed to develop or test.

- Plan and architecture: [docs/PROJECT.md](docs/PROJECT.md)
- Forecasting plan and measured baseline: [docs/forecasting.md](docs/forecasting.md)
- UI plan: [docs/ui.md](docs/ui.md)
- Current state: [docs/STATUS.md](docs/STATUS.md)
- Install, run and update: [docs/install.md](docs/install.md)
- Continue in a new session: [docs/CONTINUE.md](docs/CONTINUE.md)

## License

Proprietary, all rights reserved — see [LICENSE](LICENSE). The repository is
public for a limited time for continuous integration only; that does not
grant a right to use the software.

Copyright (C) 2026 Mustafa Keceli
