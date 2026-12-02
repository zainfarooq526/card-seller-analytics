from fastapi.testclient import TestClient
from sqlalchemy import update

from app.db import User, engine
from app.main import app

from .conftest import Account

CREDS = {"email": "a@example.com", "password": "long enough"}


def test_register_login_logout():
    client = TestClient(app)
    assert client.get("/api/auth/me").status_code == 401

    res = client.post("/api/auth/register", json=CREDS)
    assert res.status_code == 201
    assert client.get("/api/auth/me").json()["email"] == "a@example.com"

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401

    assert client.post("/api/auth/login", json=CREDS).status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_session_cookie_is_httponly():
    res = TestClient(app).post("/api/auth/register", json=CREDS)
    cookie = res.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


def test_password_is_hashed_with_argon2():
    Account(**CREDS)
    with engine.connect() as conn:
        stored = conn.execute(User.__table__.select()).one().password_hash
    assert stored.startswith("$argon2") and "long enough" not in stored


def test_duplicate_email_and_short_password_rejected():
    client = TestClient(app)
    client.post("/api/auth/register", json=CREDS)
    assert client.post("/api/auth/register", json={**CREDS, "email": "A@example.com"}).status_code == 409
    assert client.post("/api/auth/register", json={"email": "b@example.com", "password": "short"}).status_code == 422


def test_wrong_password_and_lockout():
    client = TestClient(app)
    client.post("/api/auth/register", json=CREDS)
    client.post("/api/auth/logout")
    bad = {**CREDS, "password": "not the password"}
    for _ in range(5):
        assert client.post("/api/auth/login", json=bad).status_code == 401
    # locked now, even with the right password
    assert client.post("/api/auth/login", json=CREDS).status_code == 429


def test_unknown_email_looks_the_same_as_wrong_password():
    res = TestClient(app).post("/api/auth/login", json=CREDS)
    assert res.status_code == 401
    assert res.json()["detail"] == "Wrong email or password"


def test_writes_need_csrf_token(seller):
    res = seller.http.post("/api/imports", files={"file": ("a.csv", "x", "text/csv")}, data={"mapping": "{}"})
    assert res.status_code == 403
    assert res.json()["detail"] == "Bad CSRF token"


def test_demo_account_is_read_only(seller_with_sales):
    with engine.begin() as conn:
        conn.execute(update(User).values(is_demo=True))
    assert seller_with_sales.get("/api/dashboard").status_code == 200
    res = seller_with_sales.upload()
    assert res.status_code == 403
    assert "read-only" in res.json()["detail"]


def test_second_user_sees_none_of_the_first_users_data(seller_with_sales):
    other = Account(email="other@example.com")

    assert other.get("/api/dashboard").json()["kpis"]["sales_count"] == 0
    assert other.get("/api/dashboard").json()["weekly"] == []
    assert other.get("/api/items").json() == {"total": 0, "items": []}
    assert other.get("/api/imports").json() == []
    assert other.get("/api/forecast").json()["weeks"] == []
    assert other.get("/api/ai/weekly-summary").json()["bullets"] == []

    item_id = seller_with_sales.get("/api/items").json()["items"][0]["id"]
    assert other.patch(f"/api/items/{item_id}", json={"cost_basis": "1.00"}).status_code == 404
    assert other.post("/api/ai/listing", json={"item_id": item_id}).status_code == 404

    # and the same file imported by the second user is theirs, not a duplicate of the first user's
    assert other.upload().json()["imported"] == 6
    assert seller_with_sales.get("/api/dashboard").json()["kpis"]["sales_count"] == 6
