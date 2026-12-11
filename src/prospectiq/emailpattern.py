"""Detect a company's email naming convention from the addresses found on its site,
then derive addresses for people who were found by name but not by email."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter

PATTERNS = {
    "first.last": lambda f, l: f"{f}.{l}",
    "first": lambda f, l: f,
    "flast": lambda f, l: f"{f[0]}{l}",
    "firstl": lambda f, l: f"{f}{l[0]}",
    "first_last": lambda f, l: f"{f}_{l}",
    "firstlast": lambda f, l: f"{f}{l}",
    "last.first": lambda f, l: f"{l}.{f}",
    "f.last": lambda f, l: f"{f[0]}.{l}",
}


def _clean(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", s.lower())


def split_name(full: str) -> tuple[str, str]:
    parts = [p for p in re.split(r"\s+", re.sub(r"\b(dr|mr|ms|mrs)\.?\s", "", full.strip(), flags=re.I)) if p]
    return _clean(parts[0]), _clean(parts[-1]) if len(parts) > 1 else ""


def detect(known: list[tuple[str, str]]) -> tuple[str | None, float, int]:
    """known: (full name, email) pairs. Returns (pattern, confidence, support)."""
    votes = Counter()
    n = 0
    for name, email in known:
        f, l = split_name(name)
        if not f or not l:
            continue
        local = email.split("@")[0].lower()
        hits = [p for p, fn in PATTERNS.items() if fn(f, l) == local]
        if hits:
            n += 1
            for h in hits:
                votes[h] += 1 / len(hits)
    if not votes:
        return None, 0.0, 0
    pat, v = votes.most_common(1)[0]
    # confidence grows with agreeing examples and falls with disagreement
    conf = (v / n) * (1 - 0.5 ** n)
    return pat, round(conf, 2), n


def detect_from_emails(names: list[str], emails: list[str]) -> list[tuple[str, str]]:
    """Pair loose emails with names found on the same site when the email clearly belongs to that name."""
    pairs = []
    for e in emails:
        local = e.split("@")[0]
        for n in names:
            f, l = split_name(n)
            if f and l and any(fn(f, l) == local for fn in PATTERNS.values()):
                pairs.append((n, e))
                break
    return pairs


def derive(name: str, domain: str, pattern: str) -> str | None:
    f, l = split_name(name)
    if not f or not l or pattern not in PATTERNS:
        return None
    return f"{PATTERNS[pattern](f, l)}@{domain}"
