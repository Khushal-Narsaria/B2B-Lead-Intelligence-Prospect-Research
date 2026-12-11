"""Pull contacts and buying signals out of company web pages."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

EMAIL = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
OBFUSCATED = re.compile(r"([a-zA-Z0-9._%+-]+)\s*[\[\(]\s*at\s*[\]\)]\s*([a-zA-Z0-9-]+)\s*[\[\(]\s*dot\s*[\]\)]\s*([a-zA-Z]{2,})", re.I)
PHONE = re.compile(r"(?:\+91[\s-]?[6-9]\d{4}[\s-]?\d{5}|\+1[\s-]?\(?\d{3}\)?[\s-]?\d{3}[\s-]?\d{4}|\+44[\s-]?\d{2,4}[\s-]?\d{3,4}[\s-]?\d{3,4})")
ROLE_INBOXES = {"info", "sales", "hello", "contact", "support", "careers", "hr", "admin", "team", "press", "jobs"}
TECH = {
    "HubSpot": ["js.hs-scripts.com", "hubspot"], "Salesforce": ["salesforce", "force.com", "pardot"], "Zoho CRM": ["zoho"],
    "Intercom": ["intercom"], "Segment": ["cdn.segment.com"], "Google Analytics": ["googletagmanager", "google-analytics"],
    "Shopify": ["cdn.shopify.com"], "WordPress": ["wp-content"], "Freshworks": ["freshchat", "freshdesk", "freshsales"],
    "Stripe": ["js.stripe.com"], "Razorpay": ["checkout.razorpay.com"], "Mixpanel": ["mixpanel"],
}
SIGNALS = {
    "funding": r"(raised|funding round|series [a-d]\b|seed round|backed by|led by .* ventures)",
    "expansion": r"(new office|expand(ing|ed)? (to|into)|launch(ed|ing)? in|entering the .* market)",
    "product launch": r"(launch(ed|es)? (our|a|the) new|introducing|now available)",
    "leadership hire": r"(appointed|joins as|welcomes .* as|new (chief|vp|head))",
    "partnership": r"(partner(ship|ed) with|integration with)",
}
SALES_ROLES = r"(sales|account executive|sdr|bdr|business development|revenue|customer success)"


@dataclass
class Person:
    name: str
    title: str
    email: str = ""
    linkedin: str = ""


@dataclass
class PageFacts:
    emails: set = field(default_factory=set)
    role_inboxes: set = field(default_factory=set)
    phones: set = field(default_factory=set)
    people: list = field(default_factory=list)
    tech: set = field(default_factory=set)
    signals: dict = field(default_factory=dict)     # signal -> evidence sentence
    open_roles: list = field(default_factory=list)
    links: set = field(default_factory=set)


def _emails(text: str, domain: str) -> set[str]:
    found = {e.lower().rstrip(".") for e in EMAIL.findall(text)}
    found |= {f"{a}@{b}.{c}".lower() for a, b, c in OBFUSCATED.findall(text)}
    return {e for e in found if e.endswith("@" + domain) or e.endswith("." + domain)}


def parse(html: str, domain: str, url: str = "") -> PageFacts:
    soup = BeautifulSoup(html, "lxml")
    f = PageFacts()
    raw = str(soup)
    text = soup.get_text(" ", strip=True)
    for a in soup.find_all("a", href=True):
        h = a["href"]
        if h.startswith("mailto:"):
            text += " " + h[7:]
        elif h.startswith("/") or domain in h:
            f.links.add(h)
    for e in _emails(text, domain):
        (f.role_inboxes if e.split("@")[0] in ROLE_INBOXES else f.emails).add(e)
    f.phones = {re.sub(r"[\s()-]", "", p) for p in PHONE.findall(text)}
    low = raw.lower()
    f.tech = {name for name, keys in TECH.items() if any(k in low for k in keys)}
    # team cards: any element marked as a person, or h3/h4 name followed by a title line
    for card in soup.select("[class*=member], [class*=person], [class*=team-card], [itemtype*=Person]"):
        name = card.find(["h3", "h4", "strong"]) or card.find(attrs={"itemprop": "name"})
        title = card.find(class_=re.compile("title|role|position")) or card.find(attrs={"itemprop": "jobTitle"})
        if name and title:
            li = card.find("a", href=re.compile("linkedin.com/in/"))
            mail = card.find("a", href=re.compile("^mailto:"))
            f.people.append(Person(name.get_text(strip=True), title.get_text(strip=True),
                                   mail["href"][7:].lower() if mail else "", li["href"] if li else ""))
    # fallback layouts: table rows (name | title) and "<b>Name</b>, Title" lines
    if not f.people:
        title_re = re.compile(r"(ceo|cto|coo|founder|chief|vp|head|manager|lead|director|officer)", re.I)
        name_re = re.compile(r"^[A-Z][a-z]+(?: [A-Z][a-z]+){1,2}$")
        for tr in soup.find_all("tr"):
            tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(tds) >= 2 and name_re.match(tds[0]) and title_re.search(tds[1]):
                mail = tr.find("a", href=re.compile("^mailto:"))
                f.people.append(Person(tds[0], tds[1], mail["href"][7:].lower() if mail else ""))
        for b in soup.find_all(["b", "strong"]):
            nm = b.get_text(strip=True)
            rest = (b.next_sibling or "")
            rest = rest if isinstance(rest, str) else ""
            m = re.match(r"\s*[,\-–|]\s*([^<\n]{2,60})", rest)
            if name_re.match(nm) and m and title_re.search(m.group(1)):
                mail = b.parent.find("a", href=re.compile("^mailto:")) if b.parent else None
                f.people.append(Person(nm, m.group(1).strip(), mail["href"][7:].lower() if mail else ""))
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        s = sentence.lower()
        for sig, pat in SIGNALS.items():
            if sig not in f.signals and re.search(pat, s):
                f.signals[sig] = sentence.strip()[:200]
    if "career" in url or "jobs" in url:
        for h in soup.select("[class*=job], [class*=opening], li"):
            t = h.get_text(" ", strip=True)
            if 3 < len(t) < 80:
                f.open_roles.append(t)
    return f


def merge(pages: list[PageFacts]) -> PageFacts:
    out = PageFacts()
    seen = set()
    for p in pages:
        out.emails |= p.emails; out.role_inboxes |= p.role_inboxes; out.phones |= p.phones
        out.tech |= p.tech; out.links |= p.links
        for k, v in p.signals.items():
            out.signals.setdefault(k, v)
        out.open_roles += [r for r in p.open_roles if r not in out.open_roles]
        for person in p.people:
            if person.name not in seen:
                seen.add(person.name); out.people.append(person)
    return out


def sales_hiring(roles: list[str]) -> list[str]:
    return [r for r in roles if re.search(SALES_ROLES, r.lower())]
