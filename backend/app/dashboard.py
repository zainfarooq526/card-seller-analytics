"""Dashboard numbers. All the adding up happens in SQL."""

from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import Integer, case, func, select
from sqlalchemy.orm import Session

from app.auth import current_user
from app.db import Item, Sale, User, get_db

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

NET = Sale.sale_price - Sale.platform_fee - Sale.shipping_cost
# cost_basis is per unit and NULL when unknown, which makes the whole expression NULL,
# so SUM() skips those sales by itself
PROFIT = NET - Item.cost_basis * Sale.quantity
UNIT_PRICE = Sale.sale_price / Sale.quantity
BANDS = [(5, "Under $5"), (20, "$5 to $20"), (50, "$20 to $50"), (100, "$50 to $100")]
TOP_BAND = "$100 and up"


def in_range(user: User, start: date | None, end: date | None) -> list:
    conditions = [Sale.user_id == user.id]
    if start:
        conditions.append(Sale.sold_at >= datetime.combine(start, time.min, timezone.utc))
    if end:
        conditions.append(Sale.sold_at < datetime.combine(end + timedelta(days=1), time.min, timezone.utc))
    return conditions


def f(value) -> float:
    return round(float(value or 0), 2)


def kpis(db: Session, user: User, start: date | None = None, end: date | None = None) -> dict:
    row = db.execute(
        select(
            func.count(Sale.id),
            func.sum(Sale.sale_price),
            func.sum(Sale.platform_fee),
            func.sum(Sale.shipping_cost),
            func.sum(NET),
            func.sum(PROFIT),
            func.count(Item.cost_basis),
        )
        .join(Item, Item.id == Sale.item_id)
        .where(*in_range(user, start, end))
    ).one()
    count, gross, fees, shipping, net, profit, with_cost = row
    return {
        "sales_count": count,
        "gross_sales": f(gross),
        "fees": f(fees),
        "shipping": f(shipping),
        "net_revenue": f(net),
        "profit": f(profit),
        "profit_sales_count": with_cost,
        "avg_sale_price": f(gross / count) if count else 0.0,
    }


def weekly_net(db: Session, user: User, start: date | None = None, end: date | None = None) -> list[dict]:
    week = func.date_trunc("week", Sale.sold_at).label("week")
    rows = db.execute(
        select(week, func.sum(NET), func.count(Sale.id)).where(*in_range(user, start, end)).group_by(week)
        .order_by(week)
    )
    return [{"week": w.date().isoformat(), "net_revenue": f(net), "sales_count": n} for w, net, n in rows]


def by_category(db: Session, user: User, start: date | None = None, end: date | None = None) -> list[dict]:
    revenue = func.sum(Sale.sale_price)
    rows = db.execute(
        select(Item.category, revenue, func.count(Sale.id))
        .join(Item, Item.id == Sale.item_id)
        .where(*in_range(user, start, end))
        .group_by(Item.category)
        .order_by(revenue.desc())
    )
    return [{"category": c, "revenue": f(r), "sales_count": n} for c, r, n in rows]


def top_items(db: Session, user: User, start: date | None = None, end: date | None = None) -> list[dict]:
    profit = func.sum(PROFIT)
    rows = db.execute(
        select(Item.id, Item.title, profit, func.sum(Sale.quantity).cast(Integer))
        .join(Item, Item.id == Sale.item_id)
        .where(*in_range(user, start, end), Item.cost_basis.is_not(None))
        .group_by(Item.id)
        .order_by(profit.desc())
        .limit(10)
    )
    return [{"item_id": i, "title": t, "profit": f(p), "units": u} for i, t, p, u in rows]


def price_bands(db: Session, user: User, start: date | None = None, end: date | None = None) -> list[dict]:
    band = case(*[(UNIT_PRICE < limit, label) for limit, label in BANDS], else_=TOP_BAND).label("band")
    found = {
        b: (n, r)
        for b, n, r in db.execute(
            select(band, func.count(Sale.id), func.sum(Sale.sale_price)).where(*in_range(user, start, end))
            .group_by(band)
        )
    }
    labels = [label for _, label in BANDS] + [TOP_BAND]
    return [{"band": b, "sales_count": found.get(b, (0, 0))[0], "revenue": f(found.get(b, (0, 0))[1])}
            for b in labels]


@router.get("")
def dashboard(start: date | None = None, end: date | None = None,
              user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {
        "kpis": kpis(db, user, start, end),
        "weekly": weekly_net(db, user, start, end),
        "categories": by_category(db, user, start, end),
        "top_items": top_items(db, user, start, end),
        "price_bands": price_bands(db, user, start, end),
        "last_sale": (d := db.scalar(select(func.max(Sale.sold_at)).where(Sale.user_id == user.id)))
        and d.date().isoformat(),
    }
