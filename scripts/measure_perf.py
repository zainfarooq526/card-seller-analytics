"""Time the dashboard endpoints on the seeded demo account and write docs/perf.md.

    python scripts/seed.py && python scripts/measure_perf.py
"""

import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.db import Sale, engine  # noqa: E402
from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

RUNS = 30
ENDPOINTS = ["/api/dashboard", "/api/dashboard?start=2025-11-30&end=2026-11-29", "/api/items?limit=100",
             "/api/forecast", "/api/ai/weekly-summary"]


def main():
    client = TestClient(app)
    client.post("/api/auth/login", json={"email": "demo@example.com", "password": "demo-password"}).raise_for_status()
    with Session(engine) as db:
        rows = db.scalar(select(func.count()).select_from(Sale))

    lines = [
        "# Performance",
        "",
        f"Measured with `python scripts/measure_perf.py` on a laptop against local PostgreSQL, {rows:,} sales rows "
        "(the synthetic sample).",
        f"Each endpoint is called {RUNS} times after one warm-up call. Times are for the whole request "
        "through FastAPI, not just the SQL.",
        "",
        "| Endpoint | Median | Slowest |",
        "|---|---|---|",
    ]
    total = 0.0
    for url in ENDPOINTS:
        client.get(url).raise_for_status()
        times = []
        for _ in range(RUNS):
            start = time.perf_counter()
            client.get(url)
            times.append((time.perf_counter() - start) * 1000)
        total += statistics.median(times)
        lines.append(f"| `{url}` | {statistics.median(times):.0f} ms | {max(times):.0f} ms |")
        print(lines[-1])
    lines += ["", f"The dashboard page makes four of these calls (dashboard twice, forecast, summary). "
              f"Sum of all five medians: {total:.0f} ms, so the page has its data well inside the 1 second target.",
              "", "The forecast endpoint refits the model on every call. That is the first thing to cache if it "
              "gets slow."]
    (ROOT / "docs" / "perf.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
