"""Shared network access for fetchers: robots.txt check, descriptive
User-Agent, and at least 2 seconds between requests to the same host."""

from __future__ import annotations

import os
import time
import urllib.parse
import urllib.request
import urllib.robotparser

USER_AGENT = os.environ.get(
    "WHO_DECIDES_UA",
    "WhoDecides/0.1 (bilingual public calendar of Rio Grande Valley decision windows; "
    "daily check of official meeting and docket pages; python-urllib)",
)
MIN_DELAY = 2.0


class Polite:
    """One instance per host."""

    def __init__(self, host: str, min_delay: float = MIN_DELAY) -> None:
        self.host = host.rstrip("/")
        self.min_delay = max(min_delay, MIN_DELAY)
        self.last_request = 0.0
        self.robots = urllib.robotparser.RobotFileParser()
        self.robots.parse(self._get(self.host + "/robots.txt").splitlines())

    def _get(self, url: str) -> str:
        wait = self.min_delay - (time.monotonic() - self.last_request)
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read().decode("utf-8", errors="replace")
        finally:
            self.last_request = time.monotonic()

    def get(self, url: str) -> str:
        if urllib.parse.urlsplit(url).netloc != urllib.parse.urlsplit(self.host).netloc:
            raise ValueError(f"{url} is not on {self.host}")
        if not self.robots.can_fetch(USER_AGENT, url):
            raise PermissionError(f"robots.txt disallows {url}; stopping")
        return self._get(url)
