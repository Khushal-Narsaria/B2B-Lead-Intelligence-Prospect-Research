"""Research a list of target companies end to end and measure extraction quality.

    python run.py                       # builds the offline sites, researches all of them, writes results + docs/data.js
    python run.py --live acme.com ...   # research real domains over HTTP (robots.txt respected)
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))

from prospectiq import sitegen  # noqa: E402
from prospectiq.fetch import HttpFetcher, LocalFetcher  # noqa: E402
from prospectiq.icp import load_icp  # noqa: E402
from prospectiq.research import research  # noqa: E402


def live(domains):
    f = HttpFetcher()
    for d in domains:
        c = {"name": d, "domain": d, "industry": "SaaS", "employees": 100, "city": "", "country": "India"}
        r = research(c, f, load_icp(ROOT / "config" / "icp.json"))
        print(json.dumps(r.brief, indent=2, ensure_ascii=False))


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}


def main():
    sites = ROOT / "data" / "sites"
    truth = sitegen.build(sites)
    icp = load_icp(ROOT / "config" / "icp.json")
    fetcher = LocalFetcher(sites)
    results = [research({k: t[k] for k in ("name", "domain", "industry", "employees", "city", "country")}, fetcher, icp) for t in truth]

    # ---- evaluation against ground truth
    c = Counter()
    pat_ok = pat_n = 0
    derived_ok = derived_n = 0
    for t, r in zip(truth, results):
        true_people = {p["name"] for p in t["people"]} if t["has_team_page"] else set()
        got_people = {x.name for x in r.contacts}
        c["ppl_tp"] += len(true_people & got_people); c["ppl_fp"] += len(got_people - true_people); c["ppl_fn"] += len(true_people - got_people)
        found = {x.email for x in r.contacts if x.email_source == "found on site"}
        shown = set(t["emails_shown"])
        c["em_tp"] += len(found & shown); c["em_fp"] += len(found - shown); c["em_fn"] += len(shown - found)
        ts, gs = set(t["signals"]), set(r.signals)
        c["sig_tp"] += len(ts & gs); c["sig_fp"] += len(gs - ts); c["sig_fn"] += len(ts - gs)
        tt, gt = set(t["tech"]), set(r.tech)
        c["tech_tp"] += len(tt & gt); c["tech_fp"] += len(gt - tt); c["tech_fn"] += len(tt - gt)
        tr, gr = set(t["sales_roles"]), set(r.sales_roles)
        c["role_tp"] += len(tr & gr); c["role_fp"] += len(gr - tr); c["role_fn"] += len(tr - gr)
        if r.pattern:
            pat_n += 1; pat_ok += r.pattern == t["pattern"]
        truth_email = {p["name"]: p["email"] for p in t["people"]}
        for x in r.contacts:
            if x.email_source == "derived (pattern)":
                derived_n += 1; derived_ok += x.email == truth_email.get(x.name)
    contacts = [x for r in results for x in r.contacts]
    metrics = {
        "companies": len(results), "pages_crawled": sum(r.pages_crawled for r in results),
        "people_found": len(contacts), "emails_found_on_site": sum(x.email_source == "found on site" for x in contacts),
        "emails_derived": sum(x.email_source == "derived (pattern)" for x in contacts),
        "contacts_with_email": sum(bool(x.email) for x in contacts),
        "extraction": {"people": prf(c["ppl_tp"], c["ppl_fp"], c["ppl_fn"]), "emails_on_site": prf(c["em_tp"], c["em_fp"], c["em_fn"]),
                       "buying_signals": prf(c["sig_tp"], c["sig_fp"], c["sig_fn"]), "tech_stack": prf(c["tech_tp"], c["tech_fp"], c["tech_fn"]),
                       "sales_hiring": prf(c["role_tp"], c["role_fp"], c["role_fn"])},
        "pattern_detected_for": pat_n, "pattern_accuracy": round(pat_ok / max(pat_n, 1), 3),
        "derived_email_accuracy": round(derived_ok / max(derived_n, 1), 3),
        "tiers": dict(Counter(r.tier for r in results)),
        "signals": dict(Counter(s for r in results for s in r.signals)),
        "patterns": dict(Counter(r.pattern or "none found" for r in results)),
        "tech": dict(Counter(t for r in results for t in r.tech)),
    }
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "metrics.json").write_text(json.dumps(metrics, indent=2))
    ranked = sorted(results, key=lambda r: -r.score)
    (ROOT / "results" / "briefs.json").write_text(json.dumps([r.brief for r in ranked], indent=2, ensure_ascii=False))
    with open(ROOT / "results" / "accounts.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["company", "domain", "industry", "employees", "country", "score", "tier", "signals", "sales_roles", "tech", "email_pattern", "pattern_confidence"])
        for r in ranked:
            w.writerow([r.company["name"], r.company["domain"], r.company["industry"], r.company["employees"], r.company["country"], r.score, r.tier,
                        "; ".join(r.signals), len(r.sales_roles), "; ".join(r.tech), r.pattern or "", r.pattern_confidence])
    with open(ROOT / "results" / "contacts.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["company", "domain", "tier", "name", "title", "buying_role", "email", "email_source", "confidence", "linkedin"])
        for r in ranked:
            for x in r.contacts:
                w.writerow([r.company["name"], r.company["domain"], r.tier, x.name, x.title, x.role, x.email, x.email_source, x.confidence, x.linkedin])
    build_page(ranked, metrics)
    print(json.dumps({k: metrics[k] for k in ("companies", "pages_crawled", "people_found", "emails_found_on_site", "emails_derived",
                                              "pattern_accuracy", "derived_email_accuracy", "tiers", "extraction")}, indent=1))


def build_page(ranked, m):
    ex = m["extraction"]
    rows = [{"company": r.company["name"], "domain": r.company["domain"], "industry": r.company["industry"], "emp": r.company["employees"],
             "country": r.company["country"], "score": r.score, "tier": r.tier, "signals": ", ".join(r.signals) or "-",
             "hiring": len(r.sales_roles), "dm": r.brief["contact_first"].split(" <")[0]} for r in ranked[:12]]
    contact_rows = [{"company": r.company["name"], "name": x.name, "title": x.title, "role": x.role, "email": x.email or "-",
                     "src": x.email_source or "-", "conf": x.confidence}
                    for r in ranked[:4] for x in r.contacts[:3]]
    briefs = [{"title": f"{b['company']} · Tier {b['tier']} · {b['score']}/100", "meta": b["snapshot"],
               "bullets": ["Why now: " + b["why_now"][0], "Angle: " + b["angle"], "Opener: " + b["opener"], "Contact first: " + b["contact_first"]]}
              for b in [r.brief for r in ranked[:4]]]
    sig = Counter(m["signals"]).most_common()
    pats = Counter(m["patterns"]).most_common()
    tech = Counter(m["tech"]).most_common(8)
    data = {
        "title": "B2B Lead Intelligence & Prospect Research System",
        "subtitle": "Crawls company websites, extracts people, emails, phones, tech stack, hiring and news signals, learns each company's email pattern "
                    "to derive decision-maker addresses, scores accounts against an ICP and writes a research brief for the SDR. Measured against ground truth.",
        "kpis": [
            {"label": "Companies researched", "value": str(m["companies"]), "note": f"{m['pages_crawled']} pages crawled"},
            {"label": "Contacts found", "value": str(m["people_found"]), "note": f"people F1 {ex['people']['f1']:.2f}"},
            {"label": "Contacts with email", "value": str(m["contacts_with_email"]), "note": f"{m['emails_found_on_site']} on site · {m['emails_derived']} derived"},
            {"label": "Email pattern accuracy", "value": f"{m['pattern_accuracy']:.0%}", "note": f"detected for {m['pattern_detected_for']} companies"},
            {"label": "Derived email accuracy", "value": f"{m['derived_email_accuracy']:.0%}", "note": "vs true addresses"},
            {"label": "Tier A accounts", "value": str(m["tiers"].get("A", 0)), "note": f"B {m['tiers'].get('B', 0)} · C {m['tiers'].get('C', 0)}"},
        ],
        "sections": [
            {"id": "accounts", "type": "table", "span": 2, "title": "Target account list", "sub": "Ranked by ICP fit + buying intent",
             "columns": [{"key": "company", "label": "Company"}, {"key": "domain", "label": "Domain"}, {"key": "industry", "label": "Industry"},
                         {"key": "emp", "label": "Employees", "num": True}, {"key": "country", "label": "Country"}, {"key": "score", "label": "Score", "num": True},
                         {"key": "tier", "label": "Tier", "badge": True}, {"key": "signals", "label": "Signals"}, {"key": "hiring", "label": "Sales roles open", "num": True},
                         {"key": "dm", "label": "Contact first"}], "rows": rows},
            {"id": "briefs", "type": "cards", "span": 2, "title": "Research briefs", "sub": "What an SDR reads before the first email", "items": briefs},
            {"id": "eval", "type": "bar", "title": "Extraction quality vs ground truth", "format": "pct",
             "labels": ["People", "Emails on site", "Buying signals", "Tech stack", "Sales hiring"],
             "series": [{"name": "Precision", "values": [ex[k]["precision"] for k in ex]}, {"name": "Recall", "values": [ex[k]["recall"] for k in ex]}]},
            {"id": "signals", "type": "hbar", "title": "Buying signals found", "labels": [s for s, _ in sig], "values": [v for _, v in sig], "labelWidth": 130},
            {"id": "contacts", "type": "table", "span": 2, "title": "Buying committee for the top accounts", "sub": "Found emails are certain; derived emails carry the pattern's confidence",
             "columns": [{"key": "company", "label": "Company"}, {"key": "name", "label": "Name"}, {"key": "title", "label": "Title"}, {"key": "role", "label": "Role"},
                         {"key": "email", "label": "Email"}, {"key": "src", "label": "Source"}, {"key": "conf", "label": "Confidence", "num": True, "format": "pct"}],
             "rows": contact_rows},
            {"id": "patterns", "type": "hbar", "title": "Email patterns detected", "labels": [p for p, _ in pats], "values": [v for _, v in pats], "labelWidth": 120},
            {"id": "tech", "type": "hbar", "title": "Tech stack seen on sites", "labels": [t for t, _ in tech], "values": [v for _, v in tech], "labelWidth": 130},
        ],
        "footer": "Generated by run.py · Khushal Narsaria",
    }
    (ROOT / "docs" / "data.js").write_text("window.DATA = " + json.dumps(data, ensure_ascii=False) + ";\n")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--live":
        live(sys.argv[2:])
    else:
        main()
