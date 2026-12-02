"""Save the API's answers for the demo account as JSON files for the static GitHub Pages demo.

    python scripts/seed.py && python scripts/export_demo.py

The Pages build has no backend, so it reads these files instead. They are committed to the repo.
Run this again after changing the sample data or an endpoint the demo uses.
"""

import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

OUT = ROOT / "frontend" / "public" / "demo"


def main():
    client = TestClient(app)
    me = client.post("/api/auth/login", json={"email": "demo@example.com", "password": "demo-password"})
    me.raise_for_status()
    OUT.mkdir(parents=True, exist_ok=True)

    def save(name, data):
        (OUT / f"{name}.json").write_text(json.dumps(data))
        print(f"wrote {name}.json")

    save("me", {**me.json(), "csrf_token": ""})
    everything = client.get("/api/dashboard").json()
    save("dashboard-all", everything)
    last = date.fromisoformat(everything["last_sale"])
    for days in (30, 90, 365):
        start = last - timedelta(days=days - 1)
        save(f"dashboard-{days}", client.get(f"/api/dashboard?start={start}&end={last}").json())
    save("forecast", client.get("/api/forecast").json())
    save("summary", client.get("/api/ai/weekly-summary").json())
    save("items", client.get("/api/items?limit=100").json())


if __name__ == "__main__":
    main()
