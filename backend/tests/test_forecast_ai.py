from datetime import date, timedelta
from types import SimpleNamespace

from app import ai
from app.forecast import baseline_forecast, fill_weeks, naive_value
from app.main import app

from .conftest import MAPPING


def test_naive_uses_same_week_last_year_when_there_is_a_year_of_history():
    history = [float(i) for i in range(60)]
    assert naive_value(history, 1) == 8.0   # week 60 looks at week 60 - 52
    assert naive_value(history, 3) == 10.0


def test_naive_uses_last_four_weeks_when_history_is_short():
    assert naive_value([10, 20, 30, 40, 50], 1) == 35.0


def test_baseline_band_contains_the_forecast():
    points = baseline_forecast([100, 120, 90, 110, 105, 95, 115, 100, 108, 97])
    assert len(points) == 8
    assert all(p["low"] <= p["value"] <= p["high"] for p in points)
    assert points[0]["value"] == 105.0


def test_fill_weeks_adds_zero_for_missing_weeks():
    rows = [{"week": "2026-01-05", "net_revenue": 10.0}, {"week": "2026-01-19", "net_revenue": 5.0}]
    assert fill_weeks(rows) == [(date(2026, 1, 5), 10.0), (date(2026, 1, 12), 0.0), (date(2026, 1, 19), 5.0)]


def test_forecast_needs_enough_history(seller_with_sales):
    res = seller_with_sales.get("/api/forecast").json()
    assert res["weeks"] == [] and "8 full weeks" in res["reason"]


def weekly_csv(weeks: int) -> str:
    start = date(2025, 6, 2)
    lines = ["item_title,sold_at,sale_price"]
    lines += [f"Pokemon Card,{start + timedelta(weeks=i)},{100 + i}.00" for i in range(weeks)]
    return "\n".join(lines) + "\n"


def test_forecast_endpoint_returns_next_8_weeks(seller):
    seller.upload(weekly_csv(12), mapping=MAPPING)
    res = seller.get("/api/forecast").json()
    assert res["model"] == "baseline"
    assert len(res["weeks"]) == 8
    # 12 weeks imported, the last one is treated as unfinished, so the forecast starts at week 12
    assert res["weeks"][0]["week"] == "2025-08-18"
    assert res["weeks"][0]["value"] == 108.5  # mean of 107, 108, 109, 110


def test_listing_template_when_no_api_key(seller_with_sales):
    item = seller_with_sales.get("/api/items?q=charizard").json()["items"][0]
    res = seller_with_sales.post("/api/ai/listing", json={"item_id": item["id"]}).json()
    assert res["source"] == "template"
    assert len(res["title"]) <= 80
    assert "$100.00 to $120.00" in res["description"]


class FakeClaude:
    def __init__(self, answer=None, fail=False):
        self.answer, self.fail, self.requests = answer, fail, []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **kwargs):
        self.requests.append(kwargs)
        if self.fail:
            raise RuntimeError("api down")
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=self.answer)])


def use_client(fake):
    app.dependency_overrides[ai.get_client] = lambda: fake


def teardown_function():
    app.dependency_overrides.clear()


def test_listing_from_claude_is_trimmed_to_80_chars(seller_with_sales):
    fake = FakeClaude({"title": "x" * 120, "description": "A nice card."})
    use_client(fake)
    item = seller_with_sales.get("/api/items?q=charizard").json()["items"][0]
    res = seller_with_sales.post("/api/ai/listing", json={"item_id": item["id"]}).json()

    assert res["source"] == "claude"
    assert len(res["title"]) == 80
    assert fake.requests[0]["tool_choice"] == {"type": "tool", "name": "write_listing"}
    assert "PSA 10" in fake.requests[0]["messages"][0]["content"]


def test_listing_falls_back_when_claude_fails(seller_with_sales):
    use_client(FakeClaude(fail=True))
    item = seller_with_sales.get("/api/items").json()["items"][0]
    assert seller_with_sales.post("/api/ai/listing", json={"item_id": item["id"]}).json()["source"] == "template"


def test_weekly_summary_template(seller_with_sales):
    res = seller_with_sales.get("/api/ai/weekly-summary").json()
    assert res["source"] == "template"
    assert len(res["bullets"]) == 3
    # the last 4 weeks (Jan 6 to Feb 2) hold rows 2 to 6: Pokemon 132, Dragon Ball 50, One Piece 30, Naruto 4
    assert "Pokemon was the biggest category at $132" in res["bullets"][2]


def test_weekly_summary_sends_only_totals_and_is_cached(seller_with_sales):
    fake = FakeClaude({"bullets": ["one", "two", "three"]})
    use_client(fake)
    assert seller_with_sales.get("/api/ai/weekly-summary").json() == {"bullets": ["one", "two", "three"],
                                                                     "source": "claude"}
    seller_with_sales.get("/api/ai/weekly-summary")
    assert len(fake.requests) == 1

    sent = fake.requests[0]["messages"][0]["content"]
    assert "Dragon Ball" in sent            # category totals are fine
    assert "Goku" not in sent               # item titles are not sent
    assert "buyer" not in sent.lower()
