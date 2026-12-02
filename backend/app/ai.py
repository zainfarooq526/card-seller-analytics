"""Two small Claude features. Both work without an API key by falling back to template text."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import current_user
from app.config import get_settings
from app.dashboard import by_category, kpis
from app.db import Item, Sale, User, get_db

router = APIRouter(prefix="/api/ai", tags=["ai"])

LISTING_TOOL = {
    "name": "write_listing",
    "description": "Return the listing title and description.",
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "At most 80 characters."},
            "description": {"type": "string", "description": "2 to 4 sentences, plain text."},
        },
        "required": ["title", "description"],
    },
}
SUMMARY_TOOL = {
    "name": "write_summary",
    "description": "Return exactly three short insights about the numbers.",
    "input_schema": {
        "type": "object",
        "properties": {"bullets": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 3}},
        "required": ["bullets"],
    },
}

# (user_id, week) -> summary.
# shortcut: in memory, lost on restart. Fine for one process; use a table if this ever runs on more.
summary_cache: dict[tuple[int, str], dict] = {}


def get_client():
    settings = get_settings()
    if not settings.anthropic_api_key:
        return None
    from anthropic import Anthropic

    return Anthropic(api_key=settings.anthropic_api_key, timeout=20)


def ask(client, tool: dict, system: str, content: str) -> dict:
    response = client.messages.create(
        model=get_settings().anthropic_model,
        max_tokens=500,
        system=system,
        tools=[tool],
        tool_choice={"type": "tool", "name": tool["name"]},
        messages=[{"role": "user", "content": content}],
    )
    return dict(next(b for b in response.content if b.type == "tool_use").input)


class ListingRequest(BaseModel):
    item_id: int


def similar_prices(db: Session, user: User, item: Item) -> list[float]:
    """Unit prices of the last 10 sales of items in the same category and grade."""
    rows = db.execute(
        select(Sale.sale_price / Sale.quantity)
        .join(Item, Item.id == Sale.item_id)
        .where(Sale.user_id == user.id, Item.category == item.category, Item.grade.is_not_distinct_from(item.grade))
        .order_by(Sale.sold_at.desc())
        .limit(10)
    )
    return [round(float(p), 2) for (p,) in rows]


def template_listing(item: Item, prices: list[float]) -> dict:
    parts = [item.title] + ([item.grade] if item.grade and item.grade not in item.title else [])
    description = f"{item.title}. Category: {item.category}."
    if item.grade:
        description += f" Graded {item.grade}."
    if prices:
        description += f" Similar cards have recently sold for ${min(prices):.2f} to ${max(prices):.2f}."
    description += " Ships in a top loader with tracking."
    return {"title": " ".join(parts)[:80], "description": description}


@router.post("/listing")
def write_listing(body: ListingRequest, user: User = Depends(current_user), db: Session = Depends(get_db),
                  client=Depends(get_client)):
    item = db.scalar(select(Item).where(Item.id == body.item_id, Item.user_id == user.id))
    if item is None:
        raise HTTPException(404, "Item not found")
    prices = similar_prices(db, user, item)
    if client is None:
        return {**template_listing(item, prices), "source": "template"}
    try:
        result = ask(
            client, LISTING_TOOL,
            "You write trading card listings for a small seller. Be accurate and plain. Never invent a grade, "
            "a set or a condition that isn't in the item details.",
            f"Item: {item.title}\nCategory: {item.category}\nSet: {item.set_name or 'unknown'}\n"
            f"Grade: {item.grade or 'ungraded'}\nRecent sale prices of similar items: {prices or 'none'}",
        )
        return {"title": result["title"][:80], "description": result["description"], "source": "claude"}
    except Exception:
        return {**template_listing(item, prices), "source": "template"}


def summary_stats(db: Session, user: User) -> dict | None:
    """Last 4 weeks against the 4 weeks before. Totals only: no item titles, nothing about buyers."""
    latest = db.scalar(select(Sale.sold_at).where(Sale.user_id == user.id).order_by(Sale.sold_at.desc()).limit(1))
    if latest is None:
        return None
    end = latest.date()
    mid, start = end - timedelta(days=28), end - timedelta(days=56)

    def period(a, b):
        return {"totals": kpis(db, user, a, b),
                "by_category": {c["category"]: c["revenue"] for c in by_category(db, user, a, b)}}

    return {"week": end.isoformat(), "last_4_weeks": period(mid + timedelta(days=1), end),
            "previous_4_weeks": period(start + timedelta(days=1), mid)}


def change(now: float, before: float) -> str:
    if not before:
        return "new this period"
    pct = (now - before) / before * 100
    return f"{'up' if pct >= 0 else 'down'} {abs(pct):.0f}%"


def template_summary(stats: dict) -> list[str]:
    now, before = stats["last_4_weeks"], stats["previous_4_weeks"]
    bullets = [
        f"Net revenue was ${now['totals']['net_revenue']:,.0f} over the last 4 weeks, "
        f"{change(now['totals']['net_revenue'], before['totals']['net_revenue'])} on the 4 weeks before.",
        f"Average sale price was ${now['totals']['avg_sale_price']:.2f}, "
        f"{change(now['totals']['avg_sale_price'], before['totals']['avg_sale_price'])}.",
    ]
    if now["by_category"]:
        top = max(now["by_category"], key=now["by_category"].get)
        bullets.append(f"{top} was the biggest category at ${now['by_category'][top]:,.0f}, "
                       f"{change(now['by_category'][top], before['by_category'].get(top, 0))}.")
    else:
        bullets.append("No sales in the last 4 weeks.")
    return bullets


@router.get("/weekly-summary")
def weekly_summary(user: User = Depends(current_user), db: Session = Depends(get_db), client=Depends(get_client)):
    stats = summary_stats(db, user)
    if stats is None:
        return {"bullets": [], "source": "none"}
    key = (user.id, stats["week"])
    if key in summary_cache:
        return summary_cache[key]

    result = {"bullets": template_summary(stats), "source": "template"}
    if client is not None:
        try:
            answer = ask(client, SUMMARY_TOOL,
                         "You are helping a trading card seller read their sales numbers. Write three short, "
                         "specific insights. Use only the numbers given.", str(stats))
            result = {"bullets": [str(b) for b in answer["bullets"]][:3], "source": "claude"}
        except Exception:
            pass
    summary_cache[key] = result
    return result
