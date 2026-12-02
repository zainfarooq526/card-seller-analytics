# Card Seller Analytics

[![CI](https://github.com/zainfarooq526/card-seller-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/zainfarooq526/card-seller-analytics/actions/workflows/ci.yml)

A web app for trading card sellers: upload an orders CSV and get revenue, fees, profit, top items and an 8-week revenue forecast.

**Stack:** React · TypeScript · Vite · TanStack Query · Recharts · Python · FastAPI · SQLAlchemy · Alembic · PostgreSQL · Prophet · Claude API · Docker · GitHub Actions

**Live demo (read-only, synthetic data):** https://zainfarooq526.github.io/card-seller-analytics/

![Dashboard](docs/dashboard.png)

## Why I built this

I sell trading cards on Whatnot, mostly through live shows. The seller dashboard shows what sold. I wanted to see what I kept after fees and shipping, which cards made money once I count what I paid for them, and a rough idea of the next couple of months. This app answers those three questions from an orders export.

## The data in this repo is synthetic

`sample_data/sample_orders.csv` holds 10,000 made-up orders from `scripts/make_sample.py`. The card names, price ranges, fee rates and the show-night pattern are modelled on how my own shop sells. No order, buyer or dollar amount in it is real, and every number in this README and in `docs/` comes from that file. My real export stays on my machine and is ignored by git.

## What it does

- **Accounts.** Email and password, argon2 hashes, a signed httpOnly session cookie, a CSRF token on every request that changes data, and a lockout after 5 failed logins. Every query is filtered by the logged-in user.
- **CSV import.** Upload, see the first 20 rows, match your columns to the app's fields (it guesses from the header names), import. Rows with a bad date, a negative price or a missing title are listed and can be downloaded. Good rows still go in. Importing the same file twice adds nothing.
- **Dashboard.** Gross sales, fees, shipping, net revenue, profit, number of sales and average price for a date range. Weekly revenue, revenue by category, top 10 items by profit, and sales by price band.
- **Inventory.** Every item with units sold and revenue. Cost basis and category can be edited. A category you correct stays corrected on later imports.
- **Forecast.** Net revenue for the next 8 weeks with an 80% range, drawn on the weekly chart.
- **Two small AI features.** A listing writer (title of at most 80 characters and a description, from the item and recent prices of similar cards) and a three-bullet summary of the last 4 weeks. Both fall back to template text when there is no API key, which is what the demo shows.

## Architecture

```mermaid
flowchart LR
    B[Browser: React + TanStack Query] -- /api, session cookie --> A[FastAPI]
    A --> P[(PostgreSQL)]
    A -- weekly totals only --> C[Claude API, optional]
    A --> F[Prophet / seasonal naive]
    S[scripts/export_demo.py] -- saved API responses --> G[GitHub Pages demo]
```

Tables: `users`, `imports`, `items` (one per user and title, holds category, grade and cost basis) and `sales` (one per order line, with a hash of the source row). Indexes on `sales (user_id, sold_at)` and `items (user_id, category)`, which are the two things every dashboard query filters or groups on.

## Run it locally

With Docker:

```bash
docker compose up --build
docker compose exec api python /scripts/seed.py
```

Open http://localhost:8080 and log in as `demo@example.com` / `demo-password` (read-only), or register your own account and upload `sample_data/sample_orders.csv`.

Without Docker you need Python 3.12, Node 22 and a PostgreSQL database:

```bash
cp .env.example backend/.env          # set DATABASE_URL to your database
python3.12 -m venv .venv && source .venv/bin/activate
make install
make dev                              # API on :8000, app on http://localhost:5173
make seed                             # optional: demo account with the sample data
```

No API key is needed for any of it.

## Tests

```bash
make test                             # backend + frontend
cd frontend && npx playwright test    # end to end, needs the API running
```

| | Count | What they cover |
|---|---|---|
| Backend (pytest, against PostgreSQL) | 43 | auth, CSRF, lockout, user isolation, import validation and idempotency, one test per KPI, forecast, AI features with a fake client |
| Frontend (Vitest + Testing Library) | 6 | the column-mapping step and the KPI cards |
| End to end (Playwright) | 1 | register, import the sample file, check the dashboard total, log out |

Backend line coverage is 94% ([docs/coverage.txt](docs/coverage.txt)). The KPI tests run against a six-row fixture whose expected values were worked out by hand; the table is at the top of `backend/tests/test_dashboard.py`.

CI runs all three on every push, plus ruff, eslint and `tsc --noEmit`.

## Measured numbers

All on the synthetic sample.

| What | Result | Source |
|---|---|---|
| Dashboard API, 10,000 sales | 34 ms median | [docs/perf.md](docs/perf.md) |
| Forecast, Prophet | 27.1% MAPE | [docs/forecast-backtest.md](docs/forecast-backtest.md) |
| Forecast, seasonal-naive baseline | 37.1% MAPE | same |
| Import of 10,000 rows | about 1.5 s | printed by `scripts/seed.py` |

The backtest holds out the last 12 weeks and forecasts them in three 4-week blocks, each from a model that has only seen the weeks before. Prophet beat the baseline, so it is the default. A 27% error is still large, and the backtest notes say why.

## Privacy

- Buyer columns are never stored. The import only reads the columns you match to one of seven fields (title, date, price, quantity, fee, shipping, cost). There is no field for a buyer, and a test checks that no table has a buyer or address column.
- The weekly summary sends Claude totals per category for two 4-week periods. No item titles, nothing about buyers. A test checks the outgoing message.
- The listing writer sends one item title, its category, set and grade, and up to 10 recent prices.
- The public demo is a static build that reads saved API responses for the synthetic account. It has no database behind it.

## Design decisions

- **Aggregation is done in SQL.** The KPIs are one `SELECT` with `SUM`s, the weekly chart is a `GROUP BY date_trunc('week', sold_at)`. Python only formats the result. That keeps the dashboard at tens of milliseconds on 10,000 rows and would stay fast well past that.
- **Profit skips sales with no cost basis instead of treating the cost as zero.** Cost basis is nullable, and in SQL anything minus `NULL` is `NULL`, which `SUM` ignores. Counting unknown costs as zero would overstate profit, so the card says how many sales the number is based on.
- **Idempotent import through a unique constraint.** Each row is hashed (mapped columns only) and `sales` has a unique `(user_id, row_hash)`. The insert uses `ON CONFLICT DO NOTHING`, so the database enforces it, not a check in Python that two uploads could race past.
- **Multi-tenancy is a `user_id` filter on every query,** with a test that logs in as a second user and checks every endpoint returns nothing and that editing the first user's item is a 404.
- **A baseline before a model.** Prophet's error means little alone. Next to "same week last year" it means something, and if Prophet had lost, the app would show the baseline.
- **The demo is saved API output, not a hosted backend.** Free hosts sleep or expire, and I didn't want a dead link on my resume. The cost is that the demo can't import or edit.

## What I'd do next

- Run it on a full year of my real sales and see whether the forecast error holds up.
- Tell the forecast which days have live shows. That is most of what it currently gets wrong.
- Move the login counter and the summary cache out of process memory so it can run on more than one worker.
- Track listings, not only sales, so the price-band chart can show sell-through rate.

## License

MIT
