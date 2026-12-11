"""Builds a reproducible set of company websites (home, team, contact, careers, news)
with a ground-truth file, so the crawler and extractors can be measured offline."""
from __future__ import annotations

import json
import random
from pathlib import Path

from .emailpattern import PATTERNS, split_name

INDUSTRIES = ["SaaS", "Fintech", "E-commerce", "Logistics", "HealthTech", "EdTech", "Manufacturing", "Media", "Real Estate"]
PLACES = [("Bengaluru", "India"), ("Mumbai", "India"), ("Pune", "India"), ("Hyderabad", "India"), ("Chennai", "India"),
          ("Gurugram", "India"), ("San Francisco", "United States"), ("New York", "United States"), ("Austin", "United States"),
          ("London", "United Kingdom"), ("Singapore", "Singapore"), ("Dubai", "UAE"), ("Berlin", "Germany"), ("Sydney", "Australia")]
FIRST = ["Aditya", "Neha", "Rohan", "Isha", "Varun", "Kriti", "Siddharth", "Ritu", "Manish", "Tanvi", "Abhinav", "Shreya", "Gaurav",
         "Pallavi", "Nikhil", "Aisha", "Jason", "Rachel", "Ethan", "Chloe", "Marcus", "Hannah", "Daniel", "Grace", "Leo", "Zara"]
LAST = ["Agarwal", "Bhatia", "Chopra", "Dutta", "Fernandes", "Ghosh", "Jain", "Kapoor", "Malhotra", "Mehta", "Pillai", "Saxena",
        "Thakur", "Varma", "Walker", "Brooks", "Turner", "Hughes", "Foster", "Ng", "Lim", "Ahmed", "Okafor", "Novak"]
TITLES = [("CEO & Co-founder", 1), ("CTO", 0.7), ("VP Sales", 0.6), ("Head of Revenue", 0.4), ("Chief Operating Officer", 0.4),
          ("Head of Growth", 0.5), ("Sales Manager", 0.6), ("RevOps Lead", 0.3), ("Marketing Manager", 0.6), ("Head of Product", 0.5),
          ("Finance Manager", 0.3), ("Engineering Manager", 0.4)]
TECH_TAGS = {"HubSpot": '<script src="//js.hs-scripts.com/{n}.js"></script>',
             "Salesforce": '<script src="https://go.pardot.com/pd.js"></script>',
             "Zoho CRM": '<script src="https://salesiq.zoho.in/widget"></script>',
             "Intercom": '<script src="https://widget.intercom.io/widget/x"></script>',
             "Segment": '<script src="https://cdn.segment.com/analytics.js"></script>',
             "Google Analytics": '<script src="https://www.googletagmanager.com/gtag/js"></script>',
             "Shopify": '<link href="https://cdn.shopify.com/s/files/theme.css">',
             "Razorpay": '<script src="https://checkout.razorpay.com/v1/checkout.js"></script>',
             "Stripe": '<script src="https://js.stripe.com/v3"></script>',
             "WordPress": '<link href="/wp-content/themes/site/style.css">'}
NEWS = {
    "funding": ["{c} raised ${m}M in a Series {s} round led by {v} Ventures.", "{c} has closed a seed round of ₹{m} crore backed by {v} Capital.",
                "{c} secured fresh capital of ₹{m} crore to grow the team."],
    "expansion": ["{c} is expanding into the Middle East with a new office in Dubai.", "We launched in Singapore this quarter.",
                  "{c} opened a hub in Jakarta to serve South-East Asia."],
    "product launch": ["Introducing {c} Insights, our new analytics module.", "Today we launched our new mobile app for field teams."],
    "leadership hire": ["{c} appointed {p} as Chief Revenue Officer.", "{p} joins as VP Sales to scale the go-to-market team."],
    "partnership": ["{c} announced a partnership with Tally for automated invoicing.", "New integration with Shopify is now live."],
}
DECOYS = ["Our customer BrightCart raised $5M after switching to us.", "Read how we helped a client expand into new markets."]
FILLER = ["Our customers love the new dashboard.", "We are proud of our team.", "Read our latest customer story.", "Thank you for 10,000 users."]
ROLES_SALES = ["Account Executive - Mid Market", "Sales Development Representative", "Business Development Manager", "Customer Success Manager"]
ROLES_OTHER = ["Senior Backend Engineer", "Product Designer", "Data Analyst", "HR Business Partner", "Finance Associate"]


def _page(title: str, body: str, head: str = "") -> str:
    nav = '<nav><a href="/">Home</a> <a href="/about">About</a> <a href="/team">Team</a> <a href="/careers">Careers</a> <a href="/news">News</a> <a href="/contact">Contact</a></nav>'
    return f"<!doctype html><html><head><title>{title}</title>{head}</head><body>{nav}<main>{body}</main></body></html>"


def build(root: str | Path, n: int = 150, seed: int = 21) -> list[dict]:
    rng = random.Random(seed)
    root = Path(root)
    a = ["Arka", "Bodhi", "Cognit", "Dhruv", "Ekam", "Fynd", "Gati", "Hira", "Indus", "Jiva", "Kalp", "Lekha", "Mitra", "Nidhi",
         "Ojas", "Prana", "Quill", "Rasa", "Setu", "Tara", "Udaan", "Vayu", "Yatra", "Zest"]
    b = ["ly", "labs", "hq", "works", "ai", "pay", "cart", "go", "cloud", "health", "learn", "flow"]
    names = sorted({x + y for x in a for y in b})
    rng.shuffle(names)
    truth = []
    for name in names[:n]:
        domain = name.lower() + rng.choice([".com", ".io", ".in", ".co"])
        city, country = rng.choice(PLACES)
        industry = rng.choice(INDUSTRIES)
        employees = int(rng.lognormvariate(4.8, 1.1)) + 8
        pattern = rng.choices(list(PATTERNS), weights=[40, 20, 15, 6, 5, 6, 3, 5])[0]
        people = []
        used = set()
        for t, p in TITLES:
            if rng.random() < p * 0.75:
                while True:
                    full = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
                    if full not in used:
                        used.add(full); break
                f, l = split_name(full)
                local = PATTERNS[pattern](f, l)
                if rng.random() < 0.08:  # real companies have exceptions: older accounts, clashes, nicknames
                    local = rng.choice([f"{f}{rng.randint(1, 9)}", f[:3], f"{f}.{l[0]}"])
                people.append({"name": full, "title": t, "email": f"{local}@{domain}"})
        if not any("CEO" in p["title"] for p in people):
            people.insert(0, {"name": "Arjun Bhatia", "title": "CEO & Co-founder", "email": f"{PATTERNS[pattern]('arjun', 'bhatia')}@{domain}"})
        shown = set(rng.sample(range(len(people)), k=min(len(people), rng.choice([0, 1, 1, 2, 2, 3]))))
        obfuscate = rng.random() < 0.25
        tech = sorted(rng.sample(list(TECH_TAGS), k=rng.randint(1, 4)))
        signals = sorted(rng.sample(list(NEWS), k=rng.choice([0, 0, 1, 1, 2, 3])))
        sales_roles = rng.sample(ROLES_SALES, k=rng.choice([0, 0, 1, 2, 3]))
        roles = sales_roles + rng.sample(ROLES_OTHER, k=rng.randint(0, 3))
        has_team, has_careers, has_news = rng.random() < 0.9, rng.random() < 0.8, rng.random() < 0.85
        phone = rng.choice(["+91 98{0:03d} {1:05d}", "+1 (415) 5{0:02d}-{1:04d}", "+44 20 7{0:03d} {1:04d}"]).format(rng.randint(0, 99), rng.randint(0, 9999))

        d = root / domain
        d.mkdir(parents=True, exist_ok=True)
        head = "".join(TECH_TAGS[t].format(n=rng.randint(1000, 9999)) for t in tech)
        (d / "index.html").write_text(_page(name, f"<h1>{name}</h1><p>{name} builds {industry.lower()} software for teams in {city}. "
                                                    f"{rng.choice(FILLER)}</p>", head), encoding="utf-8")
        (d / "about.html").write_text(_page("About", f"<p>Founded in {rng.randint(2012, 2023)}, {name} has about {employees} people across {city} and remote.</p>"), encoding="utf-8")
        if has_team:
            layout = rng.choices(["cards", "table", "plain"], weights=[0.6, 0.25, 0.15])[0]
            cards = []
            for i, p in enumerate(people):
                mail = ""
                if i in shown:
                    if obfuscate:
                        local, dom = p["email"].split("@")
                        stem, tld = dom.rsplit(".", 1)
                        mail = f"<span>{local} [at] {stem} [dot] {tld}</span>"
                    else:
                        mail = f'<a href="mailto:{p["email"]}">Email</a>'
                slug = p["name"].lower().replace(" ", "-")
                if layout == "cards":
                    cards.append(f'<div class="team-member"><h3>{p["name"]}</h3><p class="title">{p["title"]}</p>'
                                 f'<a href="https://www.linkedin.com/in/{slug}">LinkedIn</a> {mail}</div>')
                elif layout == "table":
                    cards.append(f'<tr><td>{p["name"]}</td><td>{p["title"]}</td><td>{mail}</td></tr>')
                else:
                    cards.append(f'<p><b>{p["name"]}</b>, {p["title"]} {mail}</p>')
            if layout == "table":
                cards = ["<table>"] + cards + ["</table>"]
            (d / "team.html").write_text(_page("Team", "<h2>Leadership</h2>" + "".join(cards)), encoding="utf-8")
        (d / "contact.html").write_text(_page("Contact", f"<p>Sales: <a href='mailto:sales@{domain}'>sales@{domain}</a> · "
                                                          f"General: hello@{domain} · Call us: {phone}</p>"), encoding="utf-8")
        if has_careers:
            (d / "careers.html").write_text(_page("Careers", "<h2>Open roles</h2><ul>" + "".join(f'<li class="job">{r}</li>' for r in roles) + "</ul>"), encoding="utf-8")
        if has_news:
            items = [rng.choice(NEWS[s]).format(c=name, m=rng.choice([3, 8, 12, 25, 40]), s=rng.choice("ABC"), v=rng.choice(["Peak", "Accel", "Blume", "Elevation"]),
                                                p=f"{rng.choice(FIRST)} {rng.choice(LAST)}") for s in signals]
            items += rng.sample(FILLER, 2) + ([rng.choice(DECOYS)] if rng.random() < 0.2 else [])
            rng.shuffle(items)
            (d / "news.html").write_text(_page("News", "".join(f"<article><p>{x}</p></article>" for x in items)), encoding="utf-8")
        truth.append({"name": name, "domain": domain, "industry": industry, "employees": employees, "city": city, "country": country,
                      "pattern": pattern, "people": people, "emails_shown": [people[i]["email"] for i in sorted(shown)] if has_team else [],
                      "has_team_page": has_team, "has_careers": has_careers, "has_news": has_news, "tech": tech,
                      "signals": signals if has_news else [], "sales_roles": sales_roles if has_careers else [], "phone": phone})
    (root.parent / "ground_truth.json").write_text(json.dumps(truth, indent=1))
    return truth
