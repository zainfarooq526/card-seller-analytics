"""Inventory: list items, edit cost basis and category."""

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth import current_user, writer
from app.db import Item, Sale, User, get_db

router = APIRouter(prefix="/api/items", tags=["items"])


class ItemUpdate(BaseModel):
    cost_basis: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    category: str | None = Field(default=None, min_length=1, max_length=60)
    clear_cost_basis: bool = False


def item_out(item: Item, units: int = 0, revenue=0) -> dict:
    return {
        "id": item.id, "title": item.title, "category": item.category, "set_name": item.set_name,
        "grade": item.grade, "cost_basis": float(item.cost_basis) if item.cost_basis is not None else None,
        "units_sold": int(units or 0), "revenue": round(float(revenue or 0), 2),
    }


@router.get("")
def list_items(q: str = "", limit: int = 50, offset: int = 0,
               user: User = Depends(current_user), db: Session = Depends(get_db)):
    where = [Item.user_id == user.id]
    if q:
        where.append(or_(Item.title.ilike(f"%{q}%"), Item.category.ilike(f"%{q}%")))
    revenue = func.sum(Sale.sale_price)
    rows = db.execute(
        select(Item, func.sum(Sale.quantity), revenue)
        .outerjoin(Sale, Sale.item_id == Item.id)
        .where(*where)
        .group_by(Item.id)
        .order_by(revenue.desc().nulls_last(), Item.id)
        .limit(min(limit, 200))
        .offset(offset)
    ).all()
    total = db.scalar(select(func.count()).select_from(Item).where(*where))
    return {"total": total, "items": [item_out(i, u, r) for i, u, r in rows]}


@router.patch("/{item_id}")
def update_item(item_id: int, body: ItemUpdate, user: User = Depends(writer), db: Session = Depends(get_db)):
    # filtering on user_id here is what stops one user editing another user's item
    item = db.scalar(select(Item).where(Item.id == item_id, Item.user_id == user.id))
    if item is None:
        raise HTTPException(404, "Item not found")
    if body.clear_cost_basis:
        item.cost_basis = None
    elif body.cost_basis is not None:
        item.cost_basis = body.cost_basis
    if body.category:
        item.category = body.category.strip()
        item.category_locked = True
    db.commit()
    return item_out(item)
