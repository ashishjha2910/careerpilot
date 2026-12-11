"""Job text and URL helpers (pure, unit-tested in tests/unit/test_jobpilot.py).

- canonical_url(): one stable URL per job so the same posting from two alerts is recognised as a duplicate.
- detect_source() / external_id_for(): map a URL or sender to a known source and its stable job id.
- fingerprint(): hash of the normalised description, the third duplicate check after (source, external id)
  and canonical URL.
- html_to_text(): readable text from alert emails and public job pages. Content from emails and web pages is
  treated as data only; nothing in it is ever interpreted as an instruction.
"""

from __future__ import annotations

import hashlib
import html
import re
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PARAMS = re.compile(
    r"^(utm_.*|ref|refid|trk|trkid|trackingid|tracking_id|src|source|from|fbclid|gclid|mc_.*|lipi|midtoken|midsig|"
    r"eid|otpToken|alertId|origin|spa|sid|cmp|campaign)$",
    re.IGNORECASE,
)

# host suffix -> source key (the keys exist in job_sources)
SOURCE_HOSTS = {
    "linkedin.com": "linkedin",
    "naukri.com": "naukri",
    "indeed.com": "indeed",
    "indeed.co.in": "indeed",
    "foundit.in": "foundit",
    "monsterindia.com": "foundit",
}
SENDER_DOMAINS = {"linkedin.com": "linkedin", "naukri.com": "naukri", "indeed.com": "indeed", "foundit.in": "foundit"}

# Stable job ids in each portal's job URLs.
_EXTERNAL_ID = {
    "linkedin": re.compile(r"/jobs/view/(?:[^/?#]*?-)?(\d{6,})"),
    "naukri": re.compile(r"-(\d{9,15})(?:[/?#]|$)"),
    "foundit": re.compile(r"-(\d{6,})(?:[/?#]|$)"),
}


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.").removeprefix("in.").removeprefix("m.")


def detect_source(url: str | None = None, sender: str | None = None) -> str | None:
    if url:
        host = _host(url)
        for suffix, key in SOURCE_HOSTS.items():
            if host == suffix or host.endswith("." + suffix):
                return key
    if sender:
        m = re.search(r"@([\w.-]+)", sender.lower())
        domain = m.group(1) if m else sender.lower()
        for suffix, key in SENDER_DOMAINS.items():
            if domain == suffix or domain.endswith("." + suffix):
                return key
    return None


def external_id_for(source: str | None, url: str) -> str | None:
    if source == "indeed":
        q = dict(parse_qsl(urlsplit(url).query))
        return q.get("jk") or q.get("vjk")
    pattern = _EXTERNAL_ID.get(source or "")
    if not pattern:
        return None
    m = pattern.search(urlsplit(url).path + ("?" if urlsplit(url).query else ""))
    return m.group(1) if m else None


def canonical_url(url: str) -> str | None:
    """Lower-case host, https, no fragment, no tracking parameters, no trailing slash. None if not http(s)."""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        return None
    host = parts.hostname.lower().removeprefix("www.")
    source = detect_source(url)
    # Portal URLs are reduced to the job id so different alert links to the same job compare equal.
    ext = external_id_for(source, url)
    if source == "linkedin" and ext:
        return f"https://linkedin.com/jobs/view/{ext}"
    if source == "indeed" and ext:
        return f"https://indeed.com/viewjob?jk={ext}"
    query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=False) if not TRACKING_PARAMS.match(k)))
    path = re.sub(r"/+$", "", parts.path) or ""
    port = f":{parts.port}" if parts.port and parts.port not in (80, 443) else ""
    return urlunsplit(("https", host + port, path, query, ""))


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(text or "")).strip()


def fingerprint(description: str | None, company: str | None = None, title: str | None = None) -> str | None:
    """Same job text from the same company and title -> same hash. None for very short descriptions."""
    body = re.sub(r"[^a-z0-9]+", " ", normalize_text(description or "").lower()).strip()
    if len(body) < 200:
        return None
    key = f"{(company or '').strip().lower()}|{(title or '').strip().lower()}|{body}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


class _TextExtractor(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "ul", "ol", "table"}
    SKIP = {"script", "style", "noscript", "head", "svg"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("• ")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(markup: str) -> str:
    p = _TextExtractor()
    p.feed(markup or "")
    p.close()
    text = "".join(p.parts)
    lines = [re.sub(r"[ \t ]+", " ", ln).strip() for ln in text.splitlines()]
    out: list[str] = []
    for ln in lines:
        if ln or (out and out[-1]):
            out.append(ln)
    return "\n".join(out).strip()
