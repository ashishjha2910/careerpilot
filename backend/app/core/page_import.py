"""Import a job from a public web page (SSRF-safe, robots.txt-respecting, size-limited).

- Every hop (including redirects and robots.txt) is validated by app.core.url_safety: http(s) only, default
  ports, no credentials in the URL, and every resolved IP must be public.
- Login-walled portal pages (LinkedIn, Naukri, Indeed, Foundit) are not fetched. Those jobs come from Gmail
  alerts or a pasted description.
- Prefers schema.org JobPosting JSON-LD (what most career sites publish), then falls back to the page title
  and visible text. The page is data: scripts never run and nothing in the text is treated as an instruction.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import urllib.robotparser
from collections.abc import Callable
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from app.core.jobtext import detect_source, html_to_text
from app.core.url_safety import Resolver, UnsafeURLError, _default_resolver, validate_public_url

USER_AGENT = "CareerPilot/1.0 (personal job tracker; single user)"
MAX_BYTES = 2_000_000
MAX_REDIRECTS = 4
TIMEOUT = 10

Fetcher = Callable[[str], tuple[int, dict[str, str], bytes]]


class ImportBlocked(Exception):
    """User-safe reason why a page can't be imported."""


@dataclass
class PageJob:
    url: str
    title: str | None = None
    company: str | None = None
    location: str | None = None
    description: str = ""
    is_remote: bool = False
    posted_at: str | None = None
    employment_type: str | None = None
    raw: dict = field(default_factory=dict)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def default_fetch(url: str) -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,text/plain"})
    try:
        with _opener.open(req, timeout=TIMEOUT) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, b""
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ImportBlocked(f"Couldn't connect to the site ({getattr(e, 'reason', e)}).") from e


def _get(url: str, fetch: Fetcher, resolver: Resolver) -> tuple[str, dict[str, str], bytes]:
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        try:
            validate_public_url(current, resolver)
        except UnsafeURLError as e:
            raise ImportBlocked(f"This address can't be imported: {e}") from e
        status, headers, body = fetch(current)
        if status in (301, 302, 303, 307, 308) and headers.get("location"):
            current = urljoin(current, headers["location"])
            continue
        if status != 200:
            raise ImportBlocked(f"The site answered HTTP {status}.")
        if len(body) > MAX_BYTES:
            raise ImportBlocked("The page is too large to import (over 2 MB).")
        return current, headers, body
    raise ImportBlocked("Too many redirects.")


def robots_allowed(url: str, fetch: Fetcher, resolver: Resolver) -> bool:
    parts = urlsplit(url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    try:
        _, _, body = _get(robots_url, fetch, resolver)
    except ImportBlocked:
        return True  # no robots.txt (or unreachable) means no stated restriction
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(body.decode("utf-8", errors="replace").splitlines())
    return rp.can_fetch(USER_AGENT, url)


class _Scripts(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.jsonld: list[str] = []
        self.title = ""
        self._in: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self._in, self._buf = "ld", []
        elif tag == "title":
            self._in, self._buf = "title", []

    def handle_endtag(self, tag):
        if self._in == "ld" and tag == "script":
            self.jsonld.append("".join(self._buf))
            self._in = None
        elif self._in == "title" and tag == "title":
            self.title = "".join(self._buf).strip()
            self._in = None

    def handle_data(self, data):
        if self._in:
            self._buf.append(data)


def _find_posting(node) -> dict | None:
    if isinstance(node, dict):
        t = node.get("@type")
        if t == "JobPosting" or (isinstance(t, list) and "JobPosting" in t):
            return node
        for v in node.values():
            found = _find_posting(v)
            if found:
                return found
    elif isinstance(node, list):
        for v in node:
            found = _find_posting(v)
            if found:
                return found
    return None


def parse_page(url: str, markup: str) -> PageJob:
    p = _Scripts()
    p.feed(markup)
    p.close()
    for block in p.jsonld:
        try:
            posting = _find_posting(json.loads(block))
        except ValueError:
            continue
        if posting:
            org = posting.get("hiringOrganization") or {}
            loc = posting.get("jobLocation") or {}
            loc = loc[0] if isinstance(loc, list) and loc else loc
            addr = (loc or {}).get("address") or {}
            location = ", ".join(x for x in [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")
                                             if isinstance(addr.get("addressCountry"), str) else None] if x) or None
            remote = str(posting.get("jobLocationType", "")).upper() == "TELECOMMUTE"
            emp = posting.get("employmentType")
            return PageJob(
                url=url, title=_s(posting.get("title")), company=_s(org.get("name") if isinstance(org, dict) else org),
                location=location, description=html_to_text(str(posting.get("description") or ""))[:50_000], is_remote=remote,
                posted_at=_s(posting.get("datePosted")), employment_type=", ".join(emp) if isinstance(emp, list) else _s(emp),
                raw={"jsonld": True},
            )
    text = html_to_text(markup)
    title = re.split(r"\s+[|\-–]\s+", p.title)[0].strip() if p.title else None
    return PageJob(url=url, title=title or None, description=text[:50_000], raw={"jsonld": False})


def _s(v) -> str | None:
    return str(v).strip()[:300] if v not in (None, "") else None


def import_page(url: str, fetch: Fetcher = default_fetch, resolver: Resolver = _default_resolver) -> PageJob:
    if detect_source(url):
        raise ImportBlocked("Job portal pages need a login and can't be imported by URL. Paste the description instead, "
                            "or let the Gmail job-alert sync pick the job up.")
    try:
        validate_public_url(url, resolver)
    except UnsafeURLError as e:
        raise ImportBlocked(f"This address can't be imported: {e}") from e
    if not robots_allowed(url, fetch, resolver):
        raise ImportBlocked("The site's robots.txt asks automated tools not to fetch this page. Paste the description instead.")
    final, headers, body = _get(url, fetch, resolver)
    ctype = headers.get("content-type", "")
    if ctype and not any(t in ctype for t in ("text/html", "application/xhtml", "text/plain")):
        raise ImportBlocked("That address isn't a web page.")
    charset = re.search(r"charset=([\w-]+)", ctype)
    markup = body.decode(charset.group(1) if charset else "utf-8", errors="replace")
    job = parse_page(final, markup)
    if len(job.description) < 200:
        raise ImportBlocked("The page didn't contain a readable job description (it may need JavaScript or a login). Paste it instead.")
    return job
