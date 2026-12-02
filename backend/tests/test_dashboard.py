"""Every expected number here was worked out by hand from FIXTURE_CSV in conftest.py.

row  item        qty  price   fee    ship  unit cost   net      profit
1    Charizard   1    100.00  11.00  0.00  60.00       89.00    29.00
2    Charizard   1    120.00  13.00  4.00  60.00       103.00   43.00
3    Luffy       2    30.00   3.50   0.00  5.00        26.50    16.50
4    Gaara       1    4.00    0.70   1.00  unknown     2.30     -
5    Pikachu     1    12.00   1.60   0.00  8.00        10.40    2.40
6    Goku (Feb)  1    50.00   5.75   0.00  unknown     44.25    -
"""

import pytest


@pytest.fixture
def data(seller_with_sales):
    return seller_with_sales.get("/api/dashboard").json()


@pytest.fixture
def january(seller_with_sales):
    return seller_with_sales.get("/api/dashboard?start=2026-01-01&end=2026-01-31").json()


def test_sales_count(data, january):
    assert data["kpis"]["sales_count"] == 6
    assert january["kpis"]["sales_count"] == 5


def test_gross_sales(data, january):
    assert data["kpis"]["gross_sales"] == 316.00
    assert january["kpis"]["gross_sales"] == 266.00


def test_fees(data, january):
    assert data["kpis"]["fees"] == 35.55
    assert january["kpis"]["fees"] == 29.80


def test_shipping(data):
    assert data["kpis"]["shipping"] == 5.00


def test_net_revenue(data, january):
    assert data["kpis"]["net_revenue"] == 275.45
    assert january["kpis"]["net_revenue"] == 231.20


def test_profit_only_counts_sales_with_a_known_cost(data):
    assert data["kpis"]["profit"] == 90.90
    assert data["kpis"]["profit_sales_count"] == 4


def test_average_sale_price(data, january):
    assert data["kpis"]["avg_sale_price"] == 52.67
    assert january["kpis"]["avg_sale_price"] == 53.20


def test_range_end_date_is_inclusive(seller_with_sales):
    res = seller_with_sales.get("/api/dashboard?start=2026-01-14&end=2026-01-14").json()
    assert res["kpis"]["sales_count"] == 1
    assert res["kpis"]["gross_sales"] == 12.00


def test_weekly_net_revenue(data):
    assert data["weekly"] == [
        {"week": "2026-01-05", "net_revenue": 218.50, "sales_count": 3},
        {"week": "2026-01-12", "net_revenue": 12.70, "sales_count": 2},
        {"week": "2026-02-02", "net_revenue": 44.25, "sales_count": 1},
    ]


def test_revenue_by_category(data):
    assert [(c["category"], c["revenue"]) for c in data["categories"]] == [
        ("Pokemon", 232.00), ("Dragon Ball", 50.00), ("One Piece", 30.00), ("Naruto", 4.00)]


def test_top_items_by_profit(data):
    assert [(t["title"], t["profit"], t["units"]) for t in data["top_items"]] == [
        ("Pokemon Charizard Holo PSA 10", 72.00, 2),
        ("One Piece Luffy Rare", 16.50, 2),
        ("Pokemon Pikachu Rare", 2.40, 1),
    ]


def test_price_bands_use_unit_price(data):
    assert [(b["band"], b["sales_count"]) for b in data["price_bands"]] == [
        ("Under $5", 1), ("$5 to $20", 2), ("$20 to $50", 0), ("$50 to $100", 1), ("$100 and up", 2)]


def test_empty_account(seller):
    res = seller.get("/api/dashboard").json()
    assert res["kpis"]["sales_count"] == 0
    assert res["kpis"]["avg_sale_price"] == 0
    assert res["last_sale"] is None
