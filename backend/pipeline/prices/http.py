"""A polite HTTP client for the price scrapers.

- Sends an honest User-Agent (settings.SCRAPER_USER_AGENT).
- Reads each site's robots.txt (cached for a day) and refuses any URL it
  disallows. If robots.txt cannot be read, it refuses everything on that
  site rather than guessing.
- Waits between requests to the same site: the longer of the site's
  Crawl-delay and settings.SCRAPER_MIN_DELAY_SECONDS.
"""

from __future__ import annotations

import threading
import time
import urllib.robotparser
from urllib.parse import urlsplit

import requests

import settings

from .base import ScrapeBlocked

ROBOTS_TTL_SECONDS = 24 * 3600


class _Host:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.next_allowed = 0.0
        self.robots: urllib.robotparser.RobotFileParser | None = None
        self.robots_fetched_at = 0.0
        self.robots_error: str | None = None


class PoliteClient:
    def __init__(
        self,
        user_agent: str | None = None,
        min_delay: float | None = None,
        timeout: float | None = None,
        session: requests.Session | None = None,
    ) -> None:
        self.user_agent = user_agent or settings.SCRAPER_USER_AGENT
        self.min_delay = settings.SCRAPER_MIN_DELAY_SECONDS if min_delay is None else min_delay
        self.timeout = timeout or settings.SCRAPER_TIMEOUT_SECONDS
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": self.user_agent})
        self._hosts: dict[str, _Host] = {}
        self._hosts_lock = threading.Lock()

    def _host(self, origin: str) -> _Host:
        with self._hosts_lock:
            return self._hosts.setdefault(origin, _Host())

    # --- robots.txt -------------------------------------------------------

    def _load_robots(self, origin: str, host: _Host) -> None:
        rp = urllib.robotparser.RobotFileParser()
        try:
            resp = self.session.get(f"{origin}/robots.txt", timeout=self.timeout)
        except requests.RequestException as exc:
            host.robots, host.robots_error = None, f"robots.txt unreachable: {exc}"
        else:
            if resp.status_code in (401, 403):
                rp.disallow_all = True
                host.robots, host.robots_error = rp, None
            elif resp.status_code >= 400:
                rp.allow_all = True  # no robots.txt means no restrictions
                host.robots, host.robots_error = rp, None
            elif "text/html" in resp.headers.get("Content-Type", "") and "user-agent" not in resp.text.lower():
                # An HTML page (e.g. an outage page) is not a robots.txt. Don't guess.
                host.robots, host.robots_error = None, "robots.txt returned an HTML page"
            else:
                rp.parse(resp.text.splitlines())
                host.robots, host.robots_error = rp, None
        host.robots_fetched_at = time.monotonic()

    def _robots_for(self, origin: str, host: _Host) -> urllib.robotparser.RobotFileParser:
        if time.monotonic() - host.robots_fetched_at > ROBOTS_TTL_SECONDS or host.robots_fetched_at == 0:
            self._wait_turn(host, delay=self.min_delay)
            self._load_robots(origin, host)
        if host.robots is None:
            raise ScrapeBlocked(f"{origin}: {host.robots_error}")
        return host.robots

    def allowed(self, url: str) -> bool:
        origin = _origin(url)
        host = self._host(origin)
        with host.lock:
            try:
                rp = self._robots_for(origin, host)
            except ScrapeBlocked:
                return False
        return rp.can_fetch(self.user_agent, url)

    # --- fetching ---------------------------------------------------------

    def _wait_turn(self, host: _Host, delay: float) -> None:
        now = time.monotonic()
        if host.next_allowed > now:
            time.sleep(host.next_allowed - now)
        host.next_allowed = time.monotonic() + delay

    def get(self, url: str) -> requests.Response:
        """GET a URL if robots.txt allows it, after waiting our turn for that site."""
        origin = _origin(url)
        host = self._host(origin)
        with host.lock:
            rp = self._robots_for(origin, host)
            if not rp.can_fetch(self.user_agent, url):
                raise ScrapeBlocked(f"robots.txt disallows {url}")
            delay = max(self.min_delay, float(rp.crawl_delay(self.user_agent) or 0))
            self._wait_turn(host, delay)
            resp = self.session.get(url, timeout=self.timeout)
        if resp.status_code in (401, 403, 429):
            raise ScrapeBlocked(f"{url} answered HTTP {resp.status_code}")
        resp.raise_for_status()
        return resp


def _origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"
