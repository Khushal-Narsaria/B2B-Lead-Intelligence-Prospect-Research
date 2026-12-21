# B2B account research

[**Browse accounts ↗**](https://khushal-narsaria.github.io/prospect-research.html) · [Run it](#run-it) · [Pipeline](#pipeline) · [Portfolio](https://khushal-narsaria.github.io/)

Open a research brief, then check the extracted fields against the evaluation results. All 150 company sites in this demo were generated for testing.

![tests](https://github.com/Khushal-Narsaria/B2B-Lead-Intelligence-Prospect-Research/actions/workflows/ci.yml/badge.svg)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)

The pipeline extracts roles, public contact fields, technology and hiring signals from company websites. It scores accounts against an ideal customer profile and produces a short research brief. Inferred email addresses are estimates.

[![B2B account research dashboard](docs/img/dashboard.png)](https://khushal-narsaria.github.io/prospect-research.html)

## Pipeline

```
domain ──► crawl (home → about / team / careers / news / contact; robots.txt, rate limit)
       ──► extract: people + titles (card, table and plain-text layouts), emails (incl. "name [at] co [dot] com"),
                    role inboxes, phones (IN / US / UK), tech stack from page scripts, open roles, news signals
       ──► email pattern: vote over (name, email) pairs → first.last / flast / first / ... with confidence
       ──► derive emails for people found without one
       ──► buying committee: decision maker / champion / influencer
       ──► ICP score (fit + intent) with evidence → Tier A / B / C
       ──► research brief: snapshot, why now, angle, opener, who to contact first
```

| Module | What it does |
| --- | --- |
| `src/prospectiq/fetch.py` | `HttpFetcher` (live, polite) and `LocalFetcher` (saved sites, for tests and the demo) |
| `src/prospectiq/extract.py` | HTML → people, emails, inboxes, phones, tech stack, signals, open roles |
| `src/prospectiq/emailpattern.py` | Email-pattern detection with confidence, and derivation |
| `src/prospectiq/persona.py` | Title → buying-committee role |
| `src/prospectiq/icp.py` | ICP fit + intent scoring with evidence; edit `config/icp.json` |
| `src/prospectiq/research.py` | One company end to end, plus the research brief |
| `src/prospectiq/sitegen.py` | Builds 150 test company websites with ground truth (three team-page layouts, obfuscated emails, naming exceptions, decoy news) |
| `run.py` | Researches every company, evaluates against ground truth, writes CSVs, briefs and the dashboard |

## Results

150 companies, 827 pages crawled. Every number below is checked against the ground truth the sites were built from.

| Extraction | Precision | Recall | F1 |
| --- | --- | --- | --- |
| people | 100.0% | 100.0% | 1.000 |
| emails on site | 100.0% | 98.5% | 0.993 |
| buying signals | 80.1% | 83.6% | 0.818 |
| tech stack | 100.0% | 100.0% | 1.000 |
| sales hiring | 100.0% | 100.0% | 1.000 |

| Contact discovery | Result |
| --- | --- |
| People found | 653 |
| Emails found on the sites | 203 |
| Emails derived from the detected pattern | 337 |
| Email pattern correct (companies where one was detected) | 100% of 109 |
| Derived emails that match the real address | 91.4% |
| Account tiers | A 44 · B 63 · C 43 |

Where it gets things wrong, and why:
- **Buying signals (80% precision):** some news pages mention a *customer's* funding ("Our customer BrightCart raised $5M"), which keyword rules read as the company's own. Some paraphrases ("opened a hub in Jakarta") are missed.
- **Derived emails (91%):** about 8% of people do not follow their company's convention (older accounts, name clashes, nicknames). The confidence score is the pattern's, so these should be verified before sending.

## Screenshots

**Target account list**

![Accounts](docs/img/accounts.png)

**Research briefs**

![Briefs](docs/img/briefs.png)

**Buying committee with found and derived emails**

![Contacts](docs/img/contacts.png)

## Example brief

```json
{
  "company": "Rasahq",
  "domain": "rasahq.in",
  "tier": "A",
  "score": 93,
  "snapshot": "SaaS · 114 employees · Sydney, Australia",
  "why_now": [
    "Recently raised money: budget for growth tooling is likely open. (\"News Home About Team Careers News Contact Rasahq has closed a seed round of ₹12 crore backed by Peak Capital.\")",
    "Hiring 1 sales role(s) (Account Executive - Mid Market): the team is scaling and process will strain.",
    "Expanding to a new market: new territory means new pipeline to manage."
  ],
  "angle": "They run HubSpot: lead with how we plug into it, not replace it.",
  "opener": "Saw the news - \"News Home About Team Careers News Contact Rasahq has closed a seed round of ₹12 crore back\" - congrats.",
  "contact_first": "Manish Agarwal (CEO & Co-founder) <magarwal@rasahq.in>",
  "champion": "Manish Hughes (RevOps Lead) <mhughes@rasahq.in>",
  "tech": [
    "Google Analytics",
    "HubSpot",
    "Salesforce",
    "WordPress"
  ]
}
```

## Run it

```bash
pip install -r requirements.txt
python run.py                                 # offline: 150 generated sites, evaluation, CSVs, dashboard data
python run.py --live example.com another.io   # live crawl of real domains
pytest -q
```

Outputs: [`results/accounts.csv`](results/accounts.csv), [`results/contacts.csv`](results/contacts.csv), [`results/briefs.json`](results/briefs.json), [`results/metrics.json`](results/metrics.json). Open `docs/index.html` for the dashboard.

## Responsible use

The live crawler identifies itself, follows robots.txt and waits between requests. It reads only public company pages. Derived emails are guesses with a confidence score and must be verified before use, and outreach must follow the anti-spam and data-protection law where the recipient is (for example India's DPDP Act, GDPR, CAN-SPAM).

## Tech

Python · BeautifulSoup · lxml · requests · vanilla JS + SVG dashboard
