"""Create the demo account and load sample_data/sample_orders.csv into it.

    python scripts/seed.py            (uses DATABASE_URL, run from the repo root)

Login afterwards with demo@example.com / demo-password. The account is read-only.
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.db import User, engine  # noqa: E402
from app.imports import suggest_mapping  # noqa: E402
from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select, update  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

EMAIL, PASSWORD = "demo@example.com", "demo-password"


def main():
    with Session(engine) as db:
        if db.scalar(select(User).where(User.email == EMAIL)):
            sys.exit("demo account already exists")

    # go through the real API so the seed data takes the same path as a user upload
    client = TestClient(app)
    csrf = client.post("/api/auth/register", json={"email": EMAIL, "password": PASSWORD}).json()["csrf_token"]
    raw = (ROOT / "sample_data" / "sample_orders.csv").read_bytes()
    header = raw.split(b"\n", 1)[0].decode().strip().split(",")
    import json

    start = time.perf_counter()
    res = client.post("/api/imports", headers={"X-CSRF-Token": csrf},
                      files={"file": ("sample_orders.csv", raw, "text/csv")},
                      data={"mapping": json.dumps(suggest_mapping(header))})
    res.raise_for_status()
    print(f"imported {res.json()['imported']} sales in {time.perf_counter() - start:.1f}s")

    with Session(engine) as db:
        db.execute(update(User).where(User.email == EMAIL).values(is_demo=True))
        db.commit()


if __name__ == "__main__":
    main()
