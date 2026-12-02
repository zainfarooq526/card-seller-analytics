from sqlalchemy import inspect

from app.db import engine
from app.imports import suggest_mapping

from .conftest import FIXTURE_CSV

HEADER = "order_id,sold_at,buyer_username,item_title,quantity,sale_price,platform_fee,shipping_cost,cost\n"


def test_preview_suggests_mapping_and_limits_rows(seller):
    many = HEADER + "".join(f"{i},2026-01-05,b,Card {i},1,5.00,0.50,0,\n" for i in range(30))
    res = seller.post("/api/imports/preview", files={"file": ("o.csv", many, "text/csv")}).json()
    assert res["total_rows"] == 30
    assert len(res["rows"]) == 20
    assert res["suggested_mapping"] == {
        "title": "item_title", "sold_at": "sold_at", "sale_price": "sale_price", "quantity": "quantity",
        "platform_fee": "platform_fee", "shipping_cost": "shipping_cost", "cost": "cost",
    }


def test_mapping_guesses_other_header_styles():
    m = suggest_mapping(["Order ID", "Buyer", "Product Name", "Order Placed At", "Sold Price", "Qty", "Seller Fee"])
    assert m["title"] == "Product Name"
    assert m["sold_at"] == "Order Placed At"
    assert m["sale_price"] == "Sold Price"
    assert m["quantity"] == "Qty"
    assert m["platform_fee"] == "Seller Fee"
    assert m["cost"] is None


def test_import_is_idempotent(seller):
    first = seller.upload().json()
    assert (first["imported"], first["duplicates"], first["error_count"]) == (6, 0, 0)
    totals = seller.get("/api/dashboard").json()["kpis"]

    second = seller.upload().json()
    assert (second["imported"], second["duplicates"]) == (0, 6)
    assert seller.get("/api/dashboard").json()["kpis"] == totals
    assert seller.get("/api/items").json()["total"] == 5


def test_bad_rows_are_reported_and_good_rows_still_import(seller):
    csv_text = HEADER + (
        "1,2026-01-05,b,Good Card,1,5.00,0.50,0,\n"
        "2,not a date,b,Bad Date,1,5.00,0.50,0,\n"
        "3,2026-01-05,b,Negative,1,-5.00,0.50,0,\n"
        "4,2026-01-05,b,,1,5.00,0.50,0,\n"
        "5,2026-01-05,b,No Price,1,,0.50,0,\n"
        "6,2026-01-05,b,Half,0.5,5.00,0.50,0,\n"
    )
    res = seller.upload(csv_text).json()
    assert res["imported"] == 1
    errors = {e["row"]: e["error"] for e in res["errors"]}
    assert "date" in errors[3]
    assert "negative" in errors[4]
    assert "title is missing" in errors[5]
    assert "sale price is missing" in errors[6]
    assert "quantity" in errors[7]
    assert res["error_count"] == len(errors) == 5


def test_us_dates_and_dollar_signs_parse(seller):
    csv_text = "item,date,price\nSome Card,01/06/2026,\"$1,234.50\"\n"
    res = seller.upload(csv_text, mapping='{"title": "item", "sold_at": "date", "sale_price": "price"}').json()
    assert res["imported"] == 1
    assert seller.get("/api/dashboard").json()["kpis"]["gross_sales"] == 1234.5


def test_missing_required_mapping_is_rejected(seller):
    res = seller.upload(mapping='{"title": "item_title"}')
    assert res.status_code == 400
    assert "sold_at" in res.json()["detail"]


def test_buyer_columns_are_never_stored(seller_with_sales):
    columns = {c["name"] for table in inspect(engine).get_table_names() for c in inspect(engine).get_columns(table)}
    assert not any("buyer" in c or "address" in c or "username" in c for c in columns)
    assert "buyer_a" not in str(seller_with_sales.get("/api/items").json())


def test_category_set_and_grade_come_from_the_title(seller_with_sales):
    items = {i["title"]: i for i in seller_with_sales.get("/api/items").json()["items"]}
    assert items["Pokemon Charizard Holo PSA 10"]["category"] == "Pokemon"
    assert items["Pokemon Charizard Holo PSA 10"]["grade"] == "PSA 10"
    assert items["Kayou Naruto Gaara Common Lot"]["category"] == "Naruto"
    assert items["Kayou Naruto Gaara Common Lot"]["set_name"] == "Kayou"
    assert items["One Piece Luffy Rare"]["cost_basis"] == 5.0  # 10.00 for a quantity of 2


def test_category_correction_survives_reimport(seller_with_sales):
    item = next(i for i in seller_with_sales.get("/api/items").json()["items"] if "Gaara" in i["title"])
    assert seller_with_sales.patch(f"/api/items/{item['id']}", json={"category": "Anime"}).status_code == 200

    more = FIXTURE_CSV + "7,2026-02-03 10:00:00,buyer_z,Kayou Naruto Gaara Common Lot,1,5.00,0.80,0.00,\n"
    assert seller_with_sales.upload(more).json()["imported"] == 1
    item = next(i for i in seller_with_sales.get("/api/items").json()["items"] if "Gaara" in i["title"])
    assert item["category"] == "Anime"
    assert item["units_sold"] == 2


def test_edit_and_clear_cost_basis(seller_with_sales):
    item = next(i for i in seller_with_sales.get("/api/items?q=goku").json()["items"])
    assert item["cost_basis"] is None
    assert seller_with_sales.patch(f"/api/items/{item['id']}", json={"cost_basis": "20.00"}).json()["cost_basis"] == 20
    # 90.90 from the other items + (50 - 5.75 - 20)
    assert seller_with_sales.get("/api/dashboard").json()["kpis"]["profit"] == 115.15
    assert seller_with_sales.patch(f"/api/items/{item['id']}", json={"clear_cost_basis": True}).json()[
        "cost_basis"] is None
    assert seller_with_sales.patch(f"/api/items/{item['id']}", json={"cost_basis": "-1"}).status_code == 422
