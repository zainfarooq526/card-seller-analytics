# Card Seller Analytics

[![CI](https://github.com/zainfarooq526/card-seller-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/zainfarooq526/card-seller-analytics/actions/workflows/ci.yml)

I sell trading cards on Whatnot, mostly on live shows. The seller dashboard tells me what sold. It doesn't tell me what I kept after fees and shipping, or which cards made money once you count what I paid for them. So I built this: upload an orders CSV, get the real numbers.

**Try it:** https://zainfarooq526.github.io/card-seller-analytics/ (read-only, fake data)

![Dashboard](docs/dashboard.png)

React + TypeScript on the front, FastAPI + PostgreSQL on the back. Prophet for the forecast.

## Before you read any numbers

Everything in this repo runs on **made-up data**. `sample_data/sample_orders.csv` is 10,000 fake orders from `scripts/make_sample.py`. I based the card names, price ranges and the "most sales happen on show nights" pattern on my own shop, but no order, buyer or dollar figure is real. My actual export stays on my laptop and git ignores it.

That matters most for the forecast section. Keep reading.

## What you can do in it

**Import.** Upload a CSV, look at the first 20 rows, match your columns to the app's fields. It guesses from the header names, so for most files you just click import. Rows with a bad date, a negative price or no title get listed with the reason, and you can download them. The good rows still go in. Upload the same file again and nothing is added.

**Dashboard.** Gross, fees, shipping, net, profit, number of sales, average price, for whatever date range you pick. Weekly revenue chart, revenue by category, top 10 items by profit, sales by price band.

**Inventory.** Every card with units sold and revenue. You can set what you paid for it and fix its category. If you correct a category it stays corrected when you import more sales of that card.

**Forecast.** Next 8 weeks of net revenue, drawn on the weekly chart with a range around it.

There are also two small AI features: one drafts a listing title and description for a card, one writes three bullets about your last 4 weeks. Both use the Claude API if you set a key and plain template text if you don't. The demo shows the template version.

You need an account to use it (email and password). Every query is filtered by the logged-in user.

## Run it

Docker is the short way:

```bash
docker compose up --build
docker compose exec api python /scripts/seed.py
```

Then http://localhost:8080. Log in as `demo@example.com` / `demo-password` to look around (that account is read-only), or register and upload `sample_data/sample_orders.csv` yourself.

Without Docker you need Python 3.12, Node 22 and a Postgres database:

```bash
cp .env.example backend/.env          # point DATABASE_URL at your database
python3.12 -m venv .venv && source .venv/bin/activate
make install
make dev                              # API on :8000, app on http://localhost:5173
make seed                             # optional, creates the demo account
```

No API key needed for anything.

## How it's put together

```mermaid
flowchart LR
    B[Browser: React + TanStack Query] -- /api, session cookie --> A[FastAPI]
    A --> P[(PostgreSQL)]
    A -- weekly totals only --> C[Claude API, optional]
    A --> F[Prophet / seasonal naive]
    S[scripts/export_demo.py] -- saved API responses --> G[GitHub Pages demo]
```

Four tables: `users`, `imports`, `items` and `sales`. An item is one card title per user and holds the category, grade and cost. A sale is one order line.

### The dashboard is SQL

The KPIs are a single `SELECT` with a handful of `SUM`s. The weekly chart is `GROUP BY date_trunc('week', sold_at)`. Python formats the result and that's it. On 10,000 sales the dashboard endpoint takes 34 ms ([docs/perf.md](docs/perf.md)).

One thing that caught me: `date_trunc('week', ...)` uses the database session's time zone, so the same sale could land in a different week depending on where Postgres thinks it is. The connection pins the time zone to UTC now.

### Profit only counts cards with a known cost

Cost is nullable. In SQL, anything minus `NULL` is `NULL`, and `SUM` skips nulls, so sales of cards with no cost drop out of the profit total without any special handling. The alternative is treating unknown cost as zero, which makes profit look better than it is. The profit card says how many sales the number covers ("from 2,424 of 4,484 sales with a known cost").

### Importing twice is safe because the database says so

Each row gets hashed (only the columns you mapped) and `sales` has a unique constraint on `(user_id, row_hash)`. The insert is `ON CONFLICT DO NOTHING`. I could have checked for duplicates in Python first, but two uploads at once would both pass the check.

### Login

Passwords are hashed with argon2. The session is a signed, httpOnly cookie. Anything that changes data needs a CSRF token in a header. Five wrong passwords locks that email for 15 minutes. The lockout counter lives in process memory, which is fine for one process and wrong for two.

### The demo has no backend

The GitHub Pages demo is the real frontend reading JSON files that `scripts/export_demo.py` saved from the real API. I did it that way because free backend hosts go to sleep or expire, and a dead demo link is worse than a limited one. The price is that you can't import or edit anything there.

## The forecast, honestly

I didn't want to show a forecast without knowing whether it's any good, so `scripts/backtest.py` holds out the last 12 weeks, forecasts them in three 4-week blocks (each from a model that has only seen earlier weeks), and compares Prophet with a dumb baseline: same week last year.

| Model | MAPE | MAE |
|---|---|---|
| Seasonal naive | 37.1% | $1,904 |
| Prophet | 27.1% | $1,370 |

Prophet wins, so the app uses it. But look closer and nearly all of that gap comes from one of the three blocks. In the other two they're level, and in the last block (the run-up to the holidays) both are about 44% off. Weekly revenue there swings between roughly $3k and $11k depending on how the shows went, and neither model knows the show schedule.

27% is too far off to decide how much inventory to buy. I show the range for that reason. And all of this is on synthetic data, so it tells you the method works, not how it would do on a real shop. [docs/forecast-backtest.md](docs/forecast-backtest.md) has the full numbers.

## What happens to buyer data

It's never stored. The import reads only the columns you match to one of seven fields (title, date, price, quantity, fee, shipping, cost), and none of the seven is a buyer. There's a test that checks no table has a buyer, username or address column.

The weekly summary sends Claude category totals for two 4-week periods and nothing else. No card titles, nothing about buyers. A test inspects the outgoing message. The listing writer sends one card title with its category, set and grade, plus up to 10 recent prices.

## Tests

```bash
make test                             # backend and frontend
cd frontend && npx playwright test    # needs the API running
```

- 43 backend tests against a real Postgres: auth, CSRF, the lockout, import validation, the dedupe, forecast maths, the AI features with a fake client. Line coverage is 94% ([docs/coverage.txt](docs/coverage.txt)).
- One test per KPI. They run on a six-row fixture and I worked out the expected values by hand. The table is at the top of `backend/tests/test_dashboard.py` if you want to check my arithmetic.
- A test that logs in as a second user and confirms they see none of the first user's data on any endpoint, and get a 404 trying to edit the first user's item.
- 6 frontend tests (Vitest) for the column-mapping step and the KPI cards.
- 1 Playwright test: register, import the sample file, check the total on the dashboard, log out. This one found a real bug, where logging out cleared the cache but left you looking at the dashboard.

CI runs all of it on every push, with ruff, eslint and `tsc --noEmit`.

## What's missing

- It has never seen my real sales. First thing to do is import a full year and see if the forecast error holds up.
- The forecast should know which days have shows. That's most of what it gets wrong.
- The price-band chart shows sales, not sell-through, because I only have sales data and not listings.
- The login counter and the summary cache are in memory. Both need to move before this runs on more than one worker.

MIT license.
