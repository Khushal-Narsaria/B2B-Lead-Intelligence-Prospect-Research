"""Map titles to buying-committee roles."""
from __future__ import annotations

import re

RULES = [
    ("decision maker", r"\b(ceo|founder|co-founder|chief|cro|coo|cto|cmo|president|vp|vice president|head of (sales|revenue|growth|business))\b"),
    ("champion", r"\b(sales manager|revops|revenue operations|sales operations|growth manager|head of marketing|director)\b"),
    ("influencer", r"\b(marketing|operations|product|engineering|finance|it)\b"),
]


def role(title: str) -> str:
    t = title.lower()
    for r, pat in RULES:
        if re.search(pat, t):
            return r
    return "other"


RANK = {"decision maker": 0, "champion": 1, "influencer": 2, "other": 3}
