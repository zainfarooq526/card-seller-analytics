# Performance

Measured with `python scripts/measure_perf.py` on a laptop against local PostgreSQL, 10,000 sales rows (the synthetic sample).
Each endpoint is called 30 times after one warm-up call. Times are for the whole request through FastAPI, not just the SQL.

| Endpoint | Median | Slowest |
|---|---|---|
| `/api/dashboard` | 34 ms | 68 ms |
| `/api/dashboard?start=2025-11-30&end=2026-11-29` | 38 ms | 48 ms |
| `/api/items?limit=100` | 17 ms | 22 ms |
| `/api/forecast` | 56 ms | 95 ms |
| `/api/ai/weekly-summary` | 9 ms | 13 ms |

The dashboard page makes four of these calls (dashboard twice, forecast, summary). Sum of all five medians: 154 ms, so the page has its data well inside the 1 second target.

The forecast endpoint refits the model on every call. That is the first thing to cache if it gets slow.
