"""Guess category, set and grade from an item title with simple keyword rules."""

import re

CATEGORY_KEYWORDS = [
    ("Naruto", ["naruto", "kayou", "boruto"]),
    ("Pokemon", ["pokemon", "pokémon", "pikachu", "charizard"]),
    ("One Piece", ["one piece", "luffy", "op0", "op-0"]),
    ("Dragon Ball", ["dragon ball", "dbz", "goku"]),
    ("Yu-Gi-Oh", ["yu-gi-oh", "yugioh", "yu gi oh"]),
    ("Sports", ["topps", "panini", "prizm", "nba", "nfl", "mlb"]),
    ("Magic", ["magic the gathering", "mtg"]),
]
SETS = ["Kayou", "Scarlet & Violet", "Sword & Shield", "Evolving Skies", "151", "Romance Dawn", "Topps", "Panini"]
GRADE = re.compile(r"\b(PSA|BGS|CGC|SGC)\s?(\d{1,2}(?:\.5)?)\b", re.IGNORECASE)


def guess_category(title: str) -> str:
    lowered = title.lower()
    for category, keywords in CATEGORY_KEYWORDS:
        if any(k in lowered for k in keywords):
            return category
    return "Other"


def guess_set(title: str) -> str | None:
    lowered = title.lower()
    return next((s for s in SETS if s.lower() in lowered), None)


def guess_grade(title: str) -> str | None:
    match = GRADE.search(title)
    return f"{match.group(1).upper()} {match.group(2)}" if match else None
