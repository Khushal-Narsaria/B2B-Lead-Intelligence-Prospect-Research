"""Research one company end to end: crawl -> extract -> email pattern -> contacts -> score -> brief."""
from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urljoin

from . import emailpattern, extract, icp as icpmod, persona

KEY_PAGES = ["about", "team", "leadership", "contact", "careers", "jobs", "news", "blog", "press"]


@dataclass
class Contact:
    name: str
    title: str
    role: str
    email: str
    email_source: str          # "found on site" | "derived (pattern)" | ""
    confidence: float
    linkedin: str = ""


@dataclass
class Research:
    company: dict
    pages_crawled: int
    contacts: list[Contact]
    role_inboxes: list[str]
    phones: list[str]
    tech: list[str]
    signals: dict
    sales_roles: list[str]
    pattern: str | None
    pattern_confidence: float
    score: int
    tier: str
    evidence: list[tuple[str, int]]
    brief: dict = field(default_factory=dict)


def crawl(fetcher, domain: str, max_pages: int = 8) -> list[tuple[str, str]]:
    home = f"https://{domain}/"
    html = fetcher.get(home)
    if not html:
        return []
    pages = [(home, html)]
    first = extract.parse(html, domain, home)
    queue = []
    for link in sorted(first.links):
        url = urljoin(home, link)
        if url.startswith(home) and any(k in url.lower() for k in KEY_PAGES) and url not in queue:
            queue.append(url)
    for url in queue[: max_pages - 1]:
        h = fetcher.get(url)
        if h:
            pages.append((url, h))
    return pages


def research(company: dict, fetcher, icp: dict | None = None) -> Research:
    icp = icp or icpmod.DEFAULT_ICP
    domain = company["domain"]
    pages = crawl(fetcher, domain)
    facts = extract.merge([extract.parse(h, domain, u) for u, h in pages])

    known = [(p.name, p.email) for p in facts.people if p.email]
    known += emailpattern.detect_from_emails([p.name for p in facts.people], sorted(facts.emails - {e for _, e in known}))
    pattern, conf, _ = emailpattern.detect(known)

    contacts = []
    by_name = dict(known)
    for p in facts.people:
        r = persona.role(p.title)
        if p.name in by_name:
            contacts.append(Contact(p.name, p.title, r, by_name[p.name], "found on site", 1.0, p.linkedin))
        elif pattern:
            contacts.append(Contact(p.name, p.title, r, emailpattern.derive(p.name, domain, pattern) or "", "derived (pattern)", conf, p.linkedin))
        else:
            contacts.append(Contact(p.name, p.title, r, "", "", 0.0, p.linkedin))
    contacts.sort(key=lambda c: (persona.RANK[c.role], -c.confidence))

    sales = extract.sales_hiring(facts.open_roles)
    has_dm = any(c.role == "decision maker" and c.email for c in contacts)
    total, tier, ev = icpmod.score(company, facts, sales, has_dm, icp)
    res = Research(company, len(pages), contacts, sorted(facts.role_inboxes), sorted(facts.phones), sorted(facts.tech),
                   facts.signals, sales, pattern, conf, total, tier, ev)
    res.brief = brief(res)
    return res


def brief(r: Research) -> dict:
    c = r.company
    why_now = []
    if "funding" in r.signals:
        why_now.append("Recently raised money: budget for growth tooling is likely open. " + f"(\"{r.signals['funding'][:110]}\")")
    if r.sales_roles:
        why_now.append(f"Hiring {len(r.sales_roles)} sales role(s) ({', '.join(r.sales_roles[:2])}): the team is scaling and process will strain.")
    if "expansion" in r.signals:
        why_now.append("Expanding to a new market: new territory means new pipeline to manage.")
    if "leadership hire" in r.signals:
        why_now.append("New leader in place: new leaders review the tool stack in their first 90 days.")
    if not why_now:
        why_now.append("No strong trigger found: good fit on profile, lower urgency.")
    dm = next((x for x in r.contacts if x.role == "decision maker" and x.email), None)
    champ = next((x for x in r.contacts if x.role == "champion" and x.email), None)
    crm = [t for t in r.tech if t in ("HubSpot", "Salesforce", "Zoho CRM", "Freshworks")]
    angle = (f"They run {crm[0]}: lead with how we plug into it, not replace it." if crm
             else "No CRM detected on the site: lead with getting the pipeline out of spreadsheets.")
    hook = next(iter(r.signals.values()), None)
    opener = (f"Saw the news - \"{hook[:90]}\" - congrats." if hook else
              f"Noticed {c['name']} is hiring for {r.sales_roles[0]}." if r.sales_roles else
              f"I work with {c['industry']} teams of about {c['employees']} people in {c['country']}.")
    return {
        "company": c["name"], "domain": c["domain"], "tier": r.tier, "score": r.score,
        "snapshot": f"{c['industry']} · {c['employees']} employees · {c['city']}, {c['country']}",
        "why_now": why_now, "angle": angle, "opener": opener,
        "contact_first": f"{dm.name} ({dm.title}) <{dm.email}>" if dm else "No decision maker with an email; start with " + (r.role_inboxes[0] if r.role_inboxes else "the contact form"),
        "champion": f"{champ.name} ({champ.title}) <{champ.email}>" if champ else None,
        "tech": r.tech,
    }
