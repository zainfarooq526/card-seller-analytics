import os

os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://localhost/cards_test")
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["FORECAST_MODEL"] = "baseline"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import ai, auth  # noqa: E402
from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

# Hand-checked numbers for this file are in test_dashboard.py
FIXTURE_CSV = """order_id,sold_at,buyer_username,item_title,quantity,sale_price,platform_fee,shipping_cost,cost
1,2026-01-05 19:00:00,buyer_a,Pokemon Charizard Holo PSA 10,1,100.00,11.00,0.00,60.00
2,2026-01-07 19:00:00,buyer_b,Pokemon Charizard Holo PSA 10,1,120.00,13.00,4.00,60.00
3,2026-01-08 12:00:00,buyer_a,One Piece Luffy Rare,2,30.00,3.50,0.00,10.00
4,2026-01-13 20:00:00,buyer_c,Kayou Naruto Gaara Common Lot,1,4.00,0.70,1.00,
5,2026-01-14 09:30:00,buyer_d,Pokemon Pikachu Rare,1,12.00,1.60,0.00,8.00
6,2026-02-02 21:00:00,buyer_b,Dragon Ball Goku Holo,1,50.00,5.75,0.00,
"""
MAPPING = ('{"title": "item_title", "sold_at": "sold_at", "sale_price": "sale_price", "quantity": "quantity", '
           '"platform_fee": "platform_fee", "shipping_cost": "shipping_cost", "cost": "cost"}')


@pytest.fixture(scope="session", autouse=True)
def schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def clean():
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    auth.failed_logins.clear()
    ai.summary_cache.clear()


class Account:
    """A logged-in test client that sends the CSRF header for you."""

    def __init__(self, email="seller@example.com", password="correct horse"):
        self.http = TestClient(app)
        res = self.http.post("/api/auth/register", json={"email": email, "password": password})
        assert res.status_code == 201, res.text
        self.id = res.json()["id"]
        self.headers = {"X-CSRF-Token": res.json()["csrf_token"]}

    def get(self, url, **kw):
        return self.http.get(url, **kw)

    def post(self, url, **kw):
        return self.http.post(url, headers=self.headers, **kw)

    def patch(self, url, **kw):
        return self.http.patch(url, headers=self.headers, **kw)

    def upload(self, csv_text=FIXTURE_CSV, mapping=MAPPING, name="orders.csv"):
        return self.post("/api/imports", files={"file": (name, csv_text, "text/csv")}, data={"mapping": mapping})


@pytest.fixture
def seller():
    return Account()


@pytest.fixture
def seller_with_sales(seller):
    assert seller.upload().json()["imported"] == 6
    return seller
