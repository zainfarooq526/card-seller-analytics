"""Generate sample_data/sample_orders.csv: 10,000 synthetic card sales.

Nothing in the file is real. Prices, fee rates and the show/marketplace pattern are modelled
on how a small trading-card seller on a live-auction platform sells, but every order, buyer name
and number is made up.

    python scripts/make_sample.py
"""

import csv
import math
import random
from datetime import date, datetime, timedelta
from pathlib import Path

SEED = 42
N_ORDERS = 10_000
START, END = date(2024, 1, 1), date(2026, 11, 29)
OUT = Path(__file__).resolve().parent.parent / "sample_data" / "sample_orders.csv"

# name, share of sales, characters, typical price in dollars
LINES = [
    ("Kayou Naruto", 0.34, ["Naruto Uzumaki", "Sasuke Uchiha", "Kakashi Hatake", "Itachi Uchiha", "Hashirama Senju",
                            "Minato Namikaze", "Gaara", "Jiraiya", "Madara Uchiha", "Hinata Hyuga", "Rock Lee",
                            "Tsunade"], 14),
    ("Pokemon", 0.30, ["Charizard", "Pikachu", "Umbreon", "Mewtwo", "Gengar", "Rayquaza", "Eevee", "Lugia",
                       "Greninja", "Mew", "Snorlax", "Sylveon"], 18),
    ("One Piece", 0.18, ["Monkey D. Luffy", "Roronoa Zoro", "Nami", "Portgas D. Ace", "Trafalgar Law", "Shanks",
                         "Nico Robin", "Sanji", "Yamato"], 12),
    ("Dragon Ball", 0.10, ["Son Goku", "Vegeta", "Gohan", "Frieza", "Trunks", "Piccolo", "Broly"], 9),
    ("Yu-Gi-Oh", 0.08, ["Blue-Eyes White Dragon", "Dark Magician", "Exodia", "Red-Eyes Black Dragon",
                        "Dark Magician Girl", "Kuriboh"], 8),
]
# rarity label, share, price multiplier
RARITIES = [("Common Lot", 0.20, 0.4), ("Rare", 0.30, 0.8), ("Holo", 0.22, 1.5), ("Full Art", 0.14, 3.0),
            ("Alt Art", 0.08, 6.0), ("Secret Rare", 0.06, 11.0)]
GRADES = [("", 0.72, 1.0), ("PSA 9", 0.12, 2.2), ("PSA 10", 0.10, 4.5), ("BGS 9.5", 0.06, 3.5)]


def pick(rng, options):
    return rng.choices(options, weights=[o[1] for o in options])[0]


def make_catalog(rng):
    """About 450 distinct listings, each with a base price and what the seller paid for it."""
    catalog = {}
    while len(catalog) < 450:
        line, _, characters, base = pick(rng, LINES)
        rarity, _, r_mult = pick(rng, RARITIES)
        grade, _, g_mult = pick(rng, GRADES)
        number = f"{rng.randint(1, 199):03d}"
        title = f"{line} {rng.choice(characters)} {rarity} #{number}" + (f" {grade}" if grade else "")
        price = base * r_mult * g_mult * rng.lognormvariate(0, 0.35)
        cost = round(price * rng.uniform(0.35, 0.75), 2) if rng.random() < 0.6 else None
        catalog[title] = (line, price, cost)
    return [(title, *rest) for title, rest in catalog.items()]


def week_weight(d):
    """Business grows over time, peaks before the holidays and dips in summer."""
    years_in = (d - START).days / 365
    growth = 1 + 0.55 * years_in
    season = 1 + 0.35 * math.exp(-((d.timetuple().tm_yday - 340) / 25) ** 2) - 0.15 * math.exp(
        -((d.timetuple().tm_yday - 200) / 30) ** 2)
    return growth * season


def make_dates(rng):
    days = [START + timedelta(n) for n in range((END - START).days + 1)]
    weights = []
    for d in days:
        # live shows on Tue/Thu/Sat bring most of the sales, the rest is marketplace trickle
        show = {1: 3.0, 3: 3.5, 5: 5.0}.get(d.weekday(), 0.6)
        weights.append(week_weight(d) * show * rng.uniform(0.6, 1.4))
    return sorted(rng.choices(days, weights=weights, k=N_ORDERS))


def main():
    rng = random.Random(SEED)
    catalog = make_catalog(rng)
    popularity = [rng.paretovariate(1.2) for _ in catalog]
    rows = []
    for i, day in enumerate(make_dates(rng)):
        title, _, base_price, cost = rng.choices(catalog, weights=popularity)[0]
        is_show = day.weekday() in (1, 3, 5) and rng.random() < 0.85
        # auctions swing more than fixed-price marketplace listings
        price = max(1.0, round(base_price * rng.lognormvariate(0, 0.30 if is_show else 0.10), 2))
        quantity = 1 if rng.random() < 0.93 else rng.randint(2, 4)
        total = round(price * quantity, 2)
        fee = round(total * 0.08 + total * 0.029 + 0.30, 2)
        shipping = 0.0 if rng.random() < 0.7 else round(rng.uniform(0.9, 4.8), 2)
        hour = rng.randint(18, 22) if is_show else rng.randint(8, 23)
        rows.append({
            "order_id": 1200000 + i * 7 + rng.randint(0, 6),
            "sold_at": datetime(day.year, day.month, day.day, hour, rng.randint(0, 59)).isoformat(sep=" "),
            "buyer_username": f"buyer_{rng.randint(1, 1800):04d}",
            "item_title": title,
            "quantity": quantity,
            "sale_price": f"{total:.2f}",
            "platform_fee": f"{fee:.2f}",
            "shipping_cost": f"{shipping:.2f}",
            "channel": "Show" if is_show else "Marketplace",
            "cost": f"{cost * quantity:.2f}" if cost is not None else "",
        })
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    gross = sum(float(r["sale_price"]) for r in rows)
    print(f"{len(rows)} orders, {len({r['item_title'] for r in rows})} items, gross ${gross:,.2f} -> {OUT.name}")


if __name__ == "__main__":
    main()
