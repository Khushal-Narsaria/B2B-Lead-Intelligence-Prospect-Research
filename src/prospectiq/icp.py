"""Ideal-customer-profile fit and buying-intent scoring with evidence."""
from __future__ import annotations

import json
from pathlib import Path

DEFAULT_ICP = {
    "industries": {"SaaS": 20, "Fintech": 18, "E-commerce": 15, "Logistics": 14, "HealthTech": 12, "EdTech": 10},
    "employee_range": [50, 2000],
    "regions": ["India", "United States", "United Kingdom", "Singapore", "UAE"],
    "crm_tech": ["HubSpot", "Salesforce", "Zoho CRM", "Freshworks"],
    "weights": {"size": 15, "region": 10, "crm_tech": 10, "sales_hiring": 15, "funding": 12, "expansion": 8,
                "leadership hire": 6, "product launch": 4, "partnership": 3, "reachable_dm": 10},
    "tiers": {"A": 70, "B": 50},
}


def load_icp(path: str | Path | None = None) -> dict:
    if path and Path(path).exists():
        return {**DEFAULT_ICP, **json.loads(Path(path).read_text())}
    return DEFAULT_ICP


def score(company: dict, facts, sales_roles: list[str], has_dm_email: bool, icp: dict) -> tuple[int, str, list[tuple[str, int]]]:
    w = icp["weights"]
    ev: list[tuple[str, int]] = []
    ind = icp["industries"].get(company["industry"], 0)
    ev.append((f"industry: {company['industry']}", ind))
    lo, hi = icp["employee_range"]
    if lo <= company["employees"] <= hi:
        ev.append((f"size in range ({company['employees']} employees)", w["size"]))
    elif company["employees"] > hi:
        ev.append((f"larger than range ({company['employees']})", w["size"] // 3))
    else:
        ev.append((f"too small ({company['employees']})", 0))
    if company["country"] in icp["regions"]:
        ev.append((f"region: {company['country']}", w["region"]))
    crm = sorted(set(icp["crm_tech"]) & facts.tech)
    if crm:
        ev.append((f"already uses {', '.join(crm)}", w["crm_tech"]))
    if sales_roles:
        ev.append((f"hiring {len(sales_roles)} sales role(s)", w["sales_hiring"]))
    for sig in ("funding", "expansion", "leadership hire", "product launch", "partnership"):
        if sig in facts.signals:
            ev.append((f"signal: {sig}", w[sig]))
    if has_dm_email:
        ev.append(("decision-maker email available", w["reachable_dm"]))
    total = max(0, min(100, sum(p for _, p in ev)))
    tier = "A" if total >= icp["tiers"]["A"] else "B" if total >= icp["tiers"]["B"] else "C"
    return total, tier, ev
