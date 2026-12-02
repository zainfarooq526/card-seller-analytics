"""CSV upload: preview, column mapping, validation, idempotent import."""

import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.auth import current_user, writer
from app.categories import guess_category, guess_grade, guess_set
from app.db import Import, Item, Sale, User, get_db

router = APIRouter(prefix="/api/imports", tags=["imports"])

MAX_BYTES = 10 * 1024 * 1024
REQUIRED = ["title", "sold_at", "sale_price"]
OPTIONAL = ["quantity", "platform_fee", "shipping_cost", "cost"]
# Buyer columns are deliberately not in this list. A column that isn't mapped to one of these
# fields is never read past the preview, so buyer names and addresses can't end up in the database.
FIELDS = REQUIRED + OPTIONAL
HEADER_HINTS = {
    "title": ["item_title", "title", "product name", "product", "item", "listing"],
    "sold_at": ["sold_at", "sold at", "order placed", "placed at", "date", "sold"],
    "sale_price": ["sale_price", "sold price", "sale price", "price", "total", "amount"],
    "quantity": ["quantity", "qty"],
    "platform_fee": ["platform_fee", "fee", "commission"],
    "shipping_cost": ["shipping_cost", "shipping"],
    "cost": ["cost_basis", "cost"],
}
DATE_FORMATS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%m/%d/%Y %H:%M", "%m/%d/%Y", "%m/%d/%y"]


def read_csv(raw: bytes) -> tuple[list[str], list[dict]]:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(400, "The file has no header row")
    return list(reader.fieldnames), list(reader)


def suggest_mapping(headers: list[str]) -> dict[str, str | None]:
    mapping: dict[str, str | None] = {}
    used: set[str] = set()
    for field, hints in HEADER_HINTS.items():
        match = None
        # exact header match first, then "header contains hint"
        for hint in hints:
            match = next((h for h in headers if h not in used and h.strip().lower() == hint), None)
            if match:
                break
        if not match:
            for hint in hints:
                match = next((h for h in headers if h not in used and hint in h.strip().lower()), None)
                if match:
                    break
        mapping[field] = match
        if match:
            used.add(match)
    return mapping


def parse_date(value: str) -> datetime:
    value = value.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    raise ValueError(f"can't read date '{value}'")


def parse_money(value: str, name: str, required: bool = False) -> Decimal | None:
    value = (value or "").strip().replace("$", "").replace(",", "")
    if not value:
        if required:
            raise ValueError(f"{name} is missing")
        return None
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise ValueError(f"{name} '{value}' is not a number") from None
    if amount < 0:
        raise ValueError(f"{name} is negative")
    return amount.quantize(Decimal("0.01"))


def parse_row(row: dict, mapping: dict) -> dict:
    def cell(field: str) -> str:
        column = mapping.get(field)
        return (row.get(column) or "") if column else ""

    title = cell("title").strip()
    if not title:
        raise ValueError("title is missing")
    quantity_text = cell("quantity").strip() or "1"
    if not quantity_text.isdigit() or int(quantity_text) < 1:
        raise ValueError(f"quantity '{quantity_text}' is not a positive whole number")
    return {
        "title": title[:300],
        "sold_at": parse_date(cell("sold_at")),
        "sale_price": parse_money(cell("sale_price"), "sale price", required=True),
        "quantity": int(quantity_text),
        "platform_fee": parse_money(cell("platform_fee"), "fee") or Decimal(0),
        "shipping_cost": parse_money(cell("shipping_cost"), "shipping") or Decimal(0),
        "cost": parse_money(cell("cost"), "cost"),
    }


def row_hash(row: dict, mapping: dict) -> str:
    """Hash of the mapped cells only, so re-uploading the same file adds nothing."""
    values = [(field, (row.get(mapping[field]) or "").strip()) for field in FIELDS if mapping.get(field)]
    return hashlib.sha256(json.dumps(values).encode()).hexdigest()


@router.post("/preview")
async def preview(file: UploadFile = File(...), user: User = Depends(current_user)):
    headers, rows = read_csv(await file.read(MAX_BYTES + 1))
    return {
        "headers": headers,
        "rows": rows[:20],
        "total_rows": len(rows),
        "suggested_mapping": suggest_mapping(headers),
        "fields": {"required": REQUIRED, "optional": OPTIONAL},
    }


@router.post("")
async def run_import(
    file: UploadFile = File(...),
    mapping: str = Form(...),
    user: User = Depends(writer),
    db: Session = Depends(get_db),
):
    raw = await file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "File is larger than 10 MB")
    headers, rows = read_csv(raw)
    try:
        column_for = {k: v for k, v in json.loads(mapping).items() if k in FIELDS and v}
    except (json.JSONDecodeError, AttributeError):
        raise HTTPException(400, "mapping must be a JSON object") from None
    missing = [f for f in REQUIRED if column_for.get(f) not in headers]
    if missing:
        raise HTTPException(400, f"Map a column to: {', '.join(missing)}")

    parsed, errors = [], []
    for number, row in enumerate(rows, start=2):  # row 1 is the header
        try:
            parsed.append((row_hash(row, column_for), parse_row(row, column_for)))
        except ValueError as exc:
            errors.append({"row": number, "error": str(exc), "data": {h: row.get(h) for h in column_for.values()}})

    record = Import(user_id=user.id, filename=(file.filename or "upload.csv")[:255], row_count=0)
    db.add(record)
    db.flush()

    items = {i.title: i for i in db.scalars(select(Item).where(Item.user_id == user.id))}
    for _, data in parsed:
        title = data["title"]
        if title not in items:
            items[title] = Item(user_id=user.id, title=title, category=guess_category(title),
                                set_name=guess_set(title), grade=guess_grade(title))
            db.add(items[title])
        if items[title].cost_basis is None and data["cost"] is not None:
            items[title].cost_basis = (data["cost"] / data["quantity"]).quantize(Decimal("0.01"))
    db.flush()

    inserted = 0
    for start in range(0, len(parsed), 1000):
        values = [
            {"user_id": user.id, "item_id": items[d["title"]].id, "import_id": record.id, "row_hash": h,
             "sold_at": d["sold_at"], "quantity": d["quantity"], "sale_price": d["sale_price"],
             "platform_fee": d["platform_fee"], "shipping_cost": d["shipping_cost"]}
            for h, d in parsed[start:start + 1000]
        ]
        # the unique (user_id, row_hash) constraint is what makes the import idempotent
        new_ids = db.execute(insert(Sale).values(values).on_conflict_do_nothing().returning(Sale.id)).all()
        inserted += len(new_ids)

    record.row_count = inserted
    db.commit()
    return {
        "import_id": record.id,
        "total_rows": len(rows),
        "imported": inserted,
        "duplicates": len(parsed) - inserted,
        "errors": errors[:500],
        "error_count": len(errors),
    }


@router.get("")
def list_imports(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Import).where(Import.user_id == user.id).order_by(Import.id.desc()).limit(20))
    return [{"id": r.id, "filename": r.filename, "row_count": r.row_count, "created_at": r.created_at} for r in rows]
