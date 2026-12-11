"""SSRF-safe link checker for learning resources.

Only the HTTP status is used. The response body is never read beyond the first bytes or stored.
Each redirect hop is re-validated against app.core.url_safety before it is followed.
"""

from __future__ import annotations

import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin

from app.core.url_safety import Resolver, UnsafeURLError, _default_resolver, validate_public_url

MAX_REDIRECTS = 4
TIMEOUT_SECONDS = 8
USER_AGENT = "CareerPilot-LinkCheck/1.0 (+personal learning tracker)"


@dataclass
class LinkResult:
    status: str  # ok | redirected | broken | blocked
    http_status: int | None
    final_url: str
    detail: str


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # noqa: D401 - we follow redirects ourselves
        return None


_opener = urllib.request.build_opener(_NoRedirect)

Fetcher = Callable[[str, str], tuple[int, str | None]]


def _fetch(url: str, method: str) -> tuple[int, str | None]:
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    try:
        with _opener.open(req, timeout=TIMEOUT_SECONDS) as resp:
            if method == "GET":
                resp.read(512)
            return resp.status, resp.headers.get("Location")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("Location") if exc.headers else None


def check_link(url: str, fetch: Fetcher = _fetch, resolver: Resolver = _default_resolver) -> LinkResult:
    current = url
    redirected = False
    for _ in range(MAX_REDIRECTS + 1):
        try:
            validate_public_url(current, resolver)
        except UnsafeURLError as exc:
            return LinkResult("blocked", None, current, str(exc))
        try:
            code, location = fetch(current, "HEAD")
            if code in (403, 405, 501):  # many sites reject HEAD; retry with GET
                code, location = fetch(current, "GET")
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
