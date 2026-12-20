---
title: REST APIs, JSON, auth and pagination
summary: Calling real APIs from Python — requests, JSON, authentication methods, pagination, rate limits, retries and keeping secrets out of code.
minutes: 75
match: REST APIs, JSON, auth and pagination | REST APIs
---

## Why it matters

Infrastructure automation is mostly "call an API, process the JSON, act on it": cloud providers, CDNs (Akamai, Cloudflare), monitoring, ticketing and GitHub all expose REST APIs. Doing it robustly — auth, pagination, rate limits, retries — is what separates a script from a tool.

## REST in one minute

- **Resources** are nouns at URLs: `/users`, `/users/42`, `/zones/abc/records`.
- **Methods** are verbs: GET (read), POST (create), PUT/PATCH (update), DELETE.
- **Status codes** report the result: 200/201/204 success, 400 bad input, 401 not authenticated, 403 not allowed, 404 not found, 409 conflict, 429 rate limited, 5xx server problem.
- Data is usually **JSON** in the body, with `Content-Type: application/json`.

## The requests library

```python
import requests

resp = requests.get(
    "https://api.github.com/repos/python/cpython",
    headers={"Accept": "application/vnd.github+json"},
    timeout=10,                         # ALWAYS set a timeout; the default is to wait forever
)
resp.raise_for_status()                 # raise an exception for 4xx/5xx
repo = resp.json()                      # parse JSON into dicts/lists
print(repo["full_name"], repo["stargazers_count"])

created = requests.post("https://httpbin.org/post", json={"name": "web-01"}, timeout=10)   # json= sets the header
print(created.status_code, created.json()["json"])
```

Use a **Session** to reuse connections and shared headers:

```python
session = requests.Session()
session.headers.update({"Accept": "application/json", "User-Agent": "dns-audit/1.0"})
```

## Authentication methods

| Method | How it's sent | Notes |
| --- | --- | --- |
| API key | Header such as `X-API-Key: ...` (sometimes a query parameter — avoid: it lands in logs) | Simple; rotate regularly |
| Bearer token | `Authorization: Bearer <token>` | GitHub PATs, OAuth access tokens, JWTs |
| Basic auth | `Authorization: Basic base64(user:pass)` | Only over HTTPS |
| OAuth 2.0 | Exchange client credentials or a user consent for an access token, then Bearer | Tokens expire; refresh them |
| Request signing | Each request signed with a secret (AWS SigV4, Akamai EdgeGrid) | Secret never sent; libraries handle it |

### Keep secrets out of code

```python
import os
token = os.environ["GITHUB_TOKEN"]            # fails loudly if missing
session.headers["Authorization"] = f"Bearer {token}"
```

Put secrets in environment variables, a `.env` file loaded with `python-dotenv` (and listed in `.gitignore`), or a secrets manager. Never print them or commit them. Give tokens the minimum scopes they need.

## Pagination

APIs return large collections in pages. Three common styles:

```text
 Page number:  GET /items?page=2&per_page=100
 Offset:       GET /items?offset=200&limit=100
 Cursor:       GET /items?cursor=eyJpZCI6MTIzfQ   (response gives the next cursor; most robust)
 Link header:  Link: <https://api.github.com/...&page=3>; rel="next"   (GitHub)
```

A generator that follows `Link` headers:

```python
def get_all(session, url, params=None):
    while url:
        resp = session.get(url, params=params, timeout=10)
        resp.raise_for_status()
        yield from resp.json()
        url = resp.links.get("next", {}).get("url")   # requests parses the Link header for you
        params = None                                  # the next URL already contains them
```

## Rate limits and retries

APIs limit request rates. Signs: `429 Too Many Requests`, headers like `Retry-After`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`.

Retry **only** errors that may succeed later (429, 502, 503, 504, connection errors), with **exponential backoff** and a cap — never retry 400/401/403/404 blindly.

```python
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

retry = Retry(total=5, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504],
              allowed_methods=["GET", "PUT", "DELETE"], respect_retry_after_header=True)
session.mount("https://", HTTPAdapter(max_retries=retry))
```

Retrying POST is risky: you might create something twice. Use idempotency keys if the API supports them.

## Commands to try

```bash
cd ~/py-lab && source .venv/bin/activate && pip install requests
cat > gh_repos.py <<'EOF'
"""List a GitHub user's public repos with stars, following pagination."""
import os
import sys

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"Accept": "application/vnd.github+json", "User-Agent": "lesson-demo"})
    if token := os.environ.get("GITHUB_TOKEN"):          # optional: higher rate limit
        s.headers["Authorization"] = f"Bearer {token}"
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 502, 503, 504], respect_retry_after_header=True)
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s


def repos(session: requests.Session, user: str):
    url = f"https://api.github.com/users/{user}/repos"
    params = {"per_page": 100, "sort": "updated"}
    while url:
        r = session.get(url, params=params, timeout=10)
        r.raise_for_status()
        yield from r.json()
        url, params = r.links.get("next", {}).get("url"), None


if __name__ == "__main__":
    user = sys.argv[1] if len(sys.argv) > 1 else "ashishjha2910"
    s = make_session()
    for repo in repos(s, user):
        print(f"{repo['stargazers_count']:>5}  {repo['name']}")
EOF
python3 gh_repos.py ashishjha2910
curl -sI https://api.github.com/users/octocat | grep -i x-ratelimit     # see the rate-limit headers
```

## Common mistakes

- No `timeout=`, so one hung connection freezes the whole script.
- Ignoring status codes and calling `.json()` on an HTML error page.
- Retrying everything in a tight loop and getting your token banned.
- Tokens in source code, shell history or logs.
- Assuming one request returns everything, missing pages 2..n.

## Self-check quiz

**Q1. Why must every `requests` call have a timeout?**

> **Answer:** Without one, requests can wait forever on a stalled connection, hanging the script or worker indefinitely.

**Q2. Which errors are reasonable to retry automatically?**

> **Answer:** Transient ones: 429 (after waiting, honouring Retry-After), 502, 503, 504 and connection or timeout errors. Not 400, 401, 403 or 404, which will fail again.

**Q3. What's the advantage of cursor-based pagination over page numbers?**

> **Answer:** It stays consistent when items are added or removed between requests (no skipped or duplicated items) and is efficient for large datasets.

**Q4. Where should an API token live?**

> **Answer:** In an environment variable, a git-ignored `.env` file or a secrets manager — never in source code or committed files — with the minimum scopes required.

**Q5. What does `resp.raise_for_status()` do?**

> **Answer:** It raises an `HTTPError` if the response status is 4xx or 5xx, so failures aren't silently treated as success.

## Interview questions

**How would you write a reliable script that pulls data from a paginated, rate-limited API?**

> **Answer:** Use a session with auth from environment variables, set timeouts, follow the API's pagination (cursor or Link header) in a generator, handle 429 with backoff honouring Retry-After, retry only transient errors with a cap, validate status codes before parsing JSON, log progress and failures, and make the script idempotent so it can be rerun safely.

**Explain the difference between 401 and 403 from an API.**

> **Answer:** 401 means the request isn't authenticated — the token is missing, expired or invalid. 403 means the caller is authenticated but not allowed to do this — missing scope, permission or policy.

**What is idempotency and why does it matter when retrying API calls?**

> **Answer:** An idempotent operation has the same effect whether performed once or many times (GET, PUT, DELETE). Retrying non-idempotent calls like POST can create duplicates, so either avoid automatic retries for them or use an idempotency key the API recognises.

**How do you keep API credentials secure in automation?**

> **Answer:** Store them in a secrets manager or CI secret store, inject them as environment variables at runtime, scope them minimally, rotate them, never log them, and add secret scanning and push protection to repositories.
