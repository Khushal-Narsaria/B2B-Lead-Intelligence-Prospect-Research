"""Page fetchers. LocalFetcher reads a saved copy of each site (used for tests and the
demo); HttpFetcher crawls the live web politely: robots.txt, a user agent, a delay."""
from __future__ import annotations

import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urljoin, urlparse


class LocalFetcher:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def get(self, url: str) -> str | None:
        u = urlparse(url)
        path = u.path.strip("/") or "index"
        f = self.root / u.netloc / f"{path}.html"
        return f.read_text(encoding="utf-8") if f.exists() else None


class HttpFetcher:
    def __init__(self, user_agent: str = "prospectiq-research/1.0 (+contact: research@example.com)", delay: float = 1.0, timeout: float = 10):
        import requests
        self.s = requests.Session()
        self.s.headers["User-Agent"] = user_agent
        self.delay, self.timeout = delay, timeout
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._last = 0.0

    def allowed(self, url: str) -> bool:
        base = "{0.scheme}://{0.netloc}".format(urlparse(url))
        if base not in self._robots:
            rp = urllib.robotparser.RobotFileParser(urljoin(base, "/robots.txt"))
            try:
                rp.read()
            except Exception:
                rp = None
            self._robots[base] = rp
        rp = self._robots[base]
        return True if rp is None else rp.can_fetch(self.s.headers["User-Agent"], url)

    def get(self, url: str) -> str | None:
        if not self.allowed(url):
            return None
        wait = self.delay - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        try:
            r = self.s.get(url, timeout=self.timeout)
            return r.text if r.ok and "text/html" in r.headers.get("content-type", "") else None
        except Exception:
            return None
