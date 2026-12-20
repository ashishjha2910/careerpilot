"""SSRF-safe link checker for learning resources.

Only the HTTP status is used. The response body is never read beyond the first bytes or stored.
Each redirect hop is re-validated against app.core.url_safety before it is followed.
"""

from __future__ import annotations

import urllib.error
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin

from app.core.url_safety import Resolver, UnsafeURLError, _default_resolver, pinned_request, resolve_public_url

MAX_REDIRECTS = 4
TIMEOUT_SECONDS = 8
USER_AGENT = "CareerPilot-LinkCheck/1.0 (+personal learning tracker)"


@dataclass
class LinkResult:
    status: str  # ok | redirected | broken | blocked
    http_status: int | None
    final_url: str
    detail: str


# fetch(url, method, ip): one request over a connection to the already-validated `ip`.
Fetcher = Callable[[str, str, str], tuple[int, str | None]]


def _fetch(url: str, method: str, ip: str) -> tuple[int, str | None]:
    code, headers, _ = pinned_request(url, ip, method=method, headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
                                      timeout=TIMEOUT_SECONDS, max_bytes=512)
    return code, headers.get("location")


def check_link(url: str, fetch: Fetcher = _fetch, resolver: Resolver = _default_resolver) -> LinkResult:
    current = url
    redirected = False
    for _ in range(MAX_REDIRECTS + 1):
        try:
            ip = resolve_public_url(current, resolver)
        except UnsafeURLError as exc:
            return LinkResult("blocked", None, current, str(exc))
        try:
            code, location = fetch(current, "HEAD", ip)
            if code in (403, 405, 501):  # many sites reject HEAD; retry with GET
                code, location = fetch(current, "GET", ip)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return LinkResult("broken", None, current, f"Could not connect: {getattr(exc, 'reason', exc)}")
        if code in (301, 302, 303, 307, 308) and location:
            current = urljoin(current, location)
            redirected = True
            continue
        if 200 <= code < 300:
            return LinkResult("redirected" if redirected else "ok", code, current,
                              "Reachable" + (f" (redirects to {current})" if redirected else ""))
        if code in (401, 403, 429):
            # Reachable but refusing automated checks; not evidence the link is dead.
            return LinkResult("ok" if not redirected else "redirected", code, current, f"Site answered {code} (refuses automated checks)")
        return LinkResult("broken", code, current, f"Site answered HTTP {code}")
    return LinkResult("broken", None, current, "Too many redirects")
