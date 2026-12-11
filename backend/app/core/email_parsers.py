"""Parse job-alert emails (LinkedIn, Naukri, Indeed, Foundit) into job candidates (pure).

Alert layouts change often, so this does not depend on one exact template. It walks the HTML in order,
finds links that point at a job page of the sending portal (including links wrapped in a tracking redirect),
takes the link text as the job title and the next one or two text lines as company and location.

Email content is untrusted data. It is only parsed, never followed as instructions, and links are not
fetched here. Each candidate keeps the portal's own job id when one is available so repeat alerts
de-duplicate.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import parse_qsl, unquote, urlsplit

from app.core.jobtext import canonical_url, detect_source, external_id_for, html_to_text

JOB_PATH = {
    "linkedin": re.compile(r"/(?:comm/)?jobs/view/", re.IGNORECASE),
    "naukri": re.compile(r"/job-listings-", re.IGNORECASE),
    "indeed": re.compile(r"/(?:viewjob|rc/clk|pagead/clk|m/viewjob)", re.IGNORECASE),
    "foundit": re.compile(r"/(?:job|seeker/job-details)/", re.IGNORECASE),
}
GENERIC_TEXT = re.compile(
    r"^(view(?: job| details| all)?|apply(?: now)?|see (?:all|more)(?: jobs)?|easy apply|unsubscribe|manage alerts?|"
    r"more jobs|search jobs|job alert|save|share|learn more|click here|\d+ (?:new )?jobs?.*)$",
    re.IGNORECASE,
)
LOCATION_HINT = re.compile(
    r"\b(remote|hybrid|on-?site|india|bengaluru|bangalore|mumbai|delhi|ncr|noida|gurugram|gurgaon|hyderabad|pune|chennai|"
    r"kolkata|ahmedabad|kochi|jaipur|chandigarh|indore|usa|united states|uk|london|singapore|dubai|[a-z]+, [a-z]{2,})\b",
    re.IGNORECASE,
)
MAX_JOBS_PER_EMAIL = 50


@dataclass
class ParsedJob:
    source: str
    title: str
    company: str
    location: str | None
    url: str
    canonical_url: str | None
    external_id: str | None


class _Tokens(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tokens: list[tuple[str, str, str]] = []  # (kind, href, text)
        self._href: str | None = None
        self._buf: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "head"):
            self._skip += 1
        elif tag == "a":
            self._flush_text()
            self._href = dict(attrs).get("href") or ""
            self._buf = []
        elif tag in ("br", "p", "div", "td", "tr", "li", "span", "h1", "h2", "h3", "table") and self._href is None:
            self._flush_text()

    def handle_endtag(self, tag):
        if tag in ("style", "script", "head") and self._skip:
            self._skip -= 1
        elif tag == "a" and self._href is not None:
            self.tokens.append(("link", self._href, _clean("".join(self._buf))))
            self._href, self._buf = None, []
        elif tag in ("p", "div", "td", "tr", "li", "span", "h1", "h2", "h3", "table") and self._href is None:
            self._flush_text()

    def handle_data(self, data):
        if not self._skip:
            self._buf.append(data)

    def _flush_text(self):
        if self._href is None:
            t = _clean("".join(self._buf))
            if t:
                self.tokens.append(("text", "", t))
            self._buf = []

    def close(self):
        super().close()
        self._flush_text()


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def unwrap(href: str) -> str:
    """Follow tracking-redirect parameters (url=, u=, dest=…) that embed the real job URL, without fetching."""
    for _ in range(3):
        try:
            parts = urlsplit(href)
        except ValueError:
            return href
        inner = next((unquote(v) for k, v in parse_qsl(parts.query) if v.lower().startswith(("http://", "https://", "http%3a", "https%3a"))
                      and k.lower() in ("url", "u", "dest", "destination", "redirect", "target", "r", "link", "q")), None)
        if not inner:
            return href
        href = unquote(inner)
    return href


def _is_job_link(source: str, url: str) -> bool:
    return detect_source(url) == source and bool(JOB_PATH[source].search(urlsplit(url).path))


def parse_alert(sender: str, subject: str, html_body: str | None, text_body: str | None = None) -> list[ParsedJob]:
    source = detect_source(sender=sender)
    if source is None or source not in JOB_PATH:
        return []
    markup = html_body or ""
    if not markup and text_body:  # plain-text alerts: wrap URLs as links so one code path handles both
        markup = re.sub(r"(https?://\S+)", r'<a href="\1">\1</a>', text_body.replace("\n", "<br>"))
    p = _Tokens()
    p.feed(markup)
    p.close()

    jobs: list[ParsedJob] = []
    seen: set[str] = set()
    toks = p.tokens
    for i, (kind, href, text) in enumerate(toks):
        if kind != "link":
            continue
        url = unwrap(href)
        if not _is_job_link(source, url):
            continue
        canon = canonical_url(url)
        ext = external_id_for(source, url)
        key = ext or canon or url
        if key in seen:
            # A second link to the same job (e.g. the logo) may carry the title when the first one didn't.
            continue
        title = text if (3 <= len(text) <= 150 and not GENERIC_TEXT.match(text) and not text.startswith("http")) else ""
        # Title may sit in the text just before an icon/button link.
        if not title and i > 0 and toks[i - 1][0] == "text" and 3 <= len(toks[i - 1][2]) <= 150:
            title = toks[i - 1][2]
        if not title:
            continue
        following: list[str] = []
        for k2, _h, t2 in toks[i + 1:i + 6]:
            if k2 == "link" and t2 and not GENERIC_TEXT.match(t2) and _is_job_link(source, unwrap(_h)):
                break
            if t2 and not GENERIC_TEXT.match(t2) and t2 != title:
                following.append(t2)
            if len(following) >= 2:
                break
        company, location = "", None
        if following:
            first = following[0]
            parts = [s.strip() for s in re.split(r"\s+[·•|]\s+|\s+-\s+", first) if s.strip()]
            company = parts[0]
            if len(parts) > 1:
                location = parts[1]
            elif len(following) > 1 and (LOCATION_HINT.search(following[1]) or len(following[1]) < 60):
                location = following[1]
        if not company or len(company) > 200:
            continue
        seen.add(key)
        jobs.append(ParsedJob(source, title[:300], company[:300], (location or None) and location[:300], url[:2000], canon, ext))
        if len(jobs) >= MAX_JOBS_PER_EMAIL:
            break
    return jobs


def message_text(html_body: str | None, text_body: str | None) -> str:
    return text_body or html_to_text(html_body or "")
