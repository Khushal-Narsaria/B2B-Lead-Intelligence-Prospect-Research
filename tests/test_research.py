from prospectiq import emailpattern, extract, persona
from prospectiq.fetch import LocalFetcher
from prospectiq.research import research
from prospectiq.sitegen import build

HTML = """<html><head><script src="//js.hs-scripts.com/123.js"></script></head><body>
<div class="team-member"><h3>Neha Kapoor</h3><p class="title">VP Sales</p><a href="mailto:neha.kapoor@acme.io">mail</a></div>
<div class="team-member"><h3>Rohan Mehta</h3><p class="title">Sales Manager</p></div>
<p>Contact sales@acme.io or ravi [at] acme [dot] io, call +91 98123 45678.</p>
<p>Acme raised $12M in a Series A round led by Peak Ventures. Unrelated: our partner bob@other.com.</p>
</body></html>"""


def test_parse_page():
    f = extract.parse(HTML, "acme.io")
    assert f.emails == {"neha.kapoor@acme.io", "ravi@acme.io"}
    assert f.role_inboxes == {"sales@acme.io"}
    assert "+919812345678" in f.phones
    assert [p.name for p in f.people] == ["Neha Kapoor", "Rohan Mehta"]
    assert "HubSpot" in f.tech and "funding" in f.signals


def test_table_and_plain_layouts():
    t = extract.parse("<table><tr><td>Isha Jain</td><td>Head of Growth</td></tr></table>", "x.com")
    p = extract.parse("<p><b>Varun Saxena</b>, Chief Operating Officer</p>", "x.com")
    assert t.people[0].title == "Head of Growth" and p.people[0].name == "Varun Saxena"


def test_pattern_detection_and_derivation():
    pat, conf, n = emailpattern.detect([("Neha Kapoor", "neha.kapoor@acme.io"), ("Isha Jain", "isha.jain@acme.io")])
    assert pat == "first.last" and n == 2 and conf >= 0.7
    assert emailpattern.derive("Rohan Mehta", "acme.io", pat) == "rohan.mehta@acme.io"
    assert emailpattern.detect([("Neha Kapoor", "nkapoor@acme.io")])[0] == "flast"
    assert emailpattern.detect([("Neha Kapoor", "random@acme.io")]) == (None, 0.0, 0)


def test_personas():
    assert persona.role("CEO & Co-founder") == "decision maker"
    assert persona.role("VP Sales") == "decision maker"
    assert persona.role("RevOps Lead") == "champion"
    assert persona.role("Marketing Manager") == "influencer"


def test_end_to_end_on_generated_site(tmp_path):
    truth = build(tmp_path / "sites", n=12, seed=3)
    f = LocalFetcher(tmp_path / "sites")
    for t in truth:
        r = research({k: t[k] for k in ("name", "domain", "industry", "employees", "city", "country")}, f)
        assert r.pages_crawled >= 3
        assert r.tier in "ABC" and 0 <= r.score <= 100
        assert set(r.tech) == set(t["tech"])
        if t["has_team_page"]:
            assert {c.name for c in r.contacts} == {p["name"] for p in t["people"]}
        assert r.brief["opener"]
