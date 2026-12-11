"""Gmail (read-only) via Google OAuth 2.0 with PKCE, using only the standard library.

- Scope is gmail.readonly. CareerPilot never sends, deletes or modifies mail.
- Only job-alert senders are queried (see ALERT_QUERY); other mail is never requested.
- Tokens are encrypted at rest by the caller (TokenCipher). Nothing here logs tokens or message bodies.
- `http` is injectable so tests never touch the network.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
API = "https://gmail.googleapis.com/gmail/v1/users/me"
SCOPES = ("https://www.googleapis.com/auth/gmail.readonly", "openid", "email")
ALERT_SENDERS = ("jobalerts-noreply@linkedin.com", "jobs-listings@linkedin.com", "naukri.com", "indeed.com", "foundit.in")
ALERT_QUERY = "from:(" + " OR ".join(ALERT_SENDERS) + ")"
TIMEOUT = 20

Http = Callable[[str, str, dict[str, str], bytes | None], tuple[int, bytes]]


class GmailError(Exception):
    """Raised with a user-safe message (no tokens, no raw response bodies)."""


def default_http(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - fixed Google HTTPS endpoints only
            return resp.status, resp.read(5_000_000)
    except urllib.error.HTTPError as e:
        return e.code, e.read(20_000)
    except (urllib.error.URLError, TimeoutError) as e:
        raise GmailError("Couldn't reach Google. Check your internet connection and try again.") from e


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


@dataclass
class Tokens:
    access_token: str
    refresh_token: str | None
    expires_in: int
    scope: str
    email: str | None


class GmailClient:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str, http: Http = default_http):
        self.client_id, self.client_secret, self.redirect_uri, self.http = client_id, client_secret, redirect_uri, http

    def authorization_url(self, state: str, code_challenge: str) -> str:
        q = {
            "client_id": self.client_id, "redirect_uri": self.redirect_uri, "response_type": "code", "scope": " ".join(SCOPES),
            "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true", "state": state,
            "code_challenge": code_challenge, "code_challenge_method": "S256",
        }
        return f"{AUTH_URL}?{urllib.parse.urlencode(q)}"

    def _token_request(self, data: dict[str, str]) -> dict:
        body = urllib.parse.urlencode({**data, "client_id": self.client_id, "client_secret": self.client_secret}).encode()
        status, raw = self.http("POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, body)
        payload = _json(raw)
        if status != 200:
            err = payload.get("error", "unknown_error")
            if err == "invalid_grant":
                raise GmailError("Google rejected the authorisation (it may have expired or been revoked). Please connect Gmail again.")
            raise GmailError(f"Google token request failed ({err}).")
        return payload

    def exchange_code(self, code: str, code_verifier: str) -> Tokens:
        p = self._token_request({"grant_type": "authorization_code", "code": code, "code_verifier": code_verifier,
                                 "redirect_uri": self.redirect_uri})
        scope = p.get("scope", "")
        if "gmail.readonly" not in scope:
            raise GmailError("Read access to Gmail wasn't granted, so job alerts can't be scanned.")
        return Tokens(p["access_token"], p.get("refresh_token"), int(p.get("expires_in", 3600)), scope, _email_from_id_token(p.get("id_token")))

    def refresh(self, refresh_token: str) -> Tokens:
        p = self._token_request({"grant_type": "refresh_token", "refresh_token": refresh_token})
        return Tokens(p["access_token"], refresh_token, int(p.get("expires_in", 3600)), p.get("scope", ""), None)

    def revoke(self, token: str) -> None:
        """Best effort: ask Google to revoke the grant. Errors are ignored (tokens are deleted locally anyway)."""
        try:
            self.http("POST", REVOKE_URL, {"Content-Type": "application/x-www-form-urlencoded"},
                      urllib.parse.urlencode({"token": token}).encode())
        except Exception:  # noqa: BLE001 - network failure must not block disconnecting
            pass

    def profile_email(self, access_token: str) -> str | None:
        return self._get(access_token, "profile").get("emailAddress")

    def _get(self, access_token: str, path: str, params: dict[str, str] | None = None) -> dict:
        url = f"{API}/{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
        status, raw = self.http("GET", url, {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}, None)
        if status == 401:
            raise GmailError("Gmail access expired. Please connect Gmail again.")
        if status == 429:
            raise GmailError("Gmail rate limit reached. Try again in a few minutes.")
        if status != 200:
            raise GmailError(f"Gmail request failed (HTTP {status}).")
        return _json(raw)

    def list_alert_messages(self, access_token: str, newer_than_days: int, max_messages: int) -> list[str]:
        ids: list[str] = []
        page_token = None
        while len(ids) < max_messages:
            params = {"q": f"{ALERT_QUERY} newer_than:{newer_than_days}d", "maxResults": str(min(100, max_messages - len(ids)))}
            if page_token:
                params["pageToken"] = page_token
            data = self._get(access_token, "messages", params)
            ids += [m["id"] for m in data.get("messages", [])]
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        return ids[:max_messages]

    def get_message(self, access_token: str, message_id: str) -> dict:
        """Returns {id, sender, subject, date, html, text}."""
        if not message_id.replace("-", "").replace("_", "").isalnum():
            raise GmailError("Invalid message id.")
        m = self._get(access_token, f"messages/{message_id}", {"format": "full"})
        headers = {h["name"].lower(): h["value"] for h in m.get("payload", {}).get("headers", [])}
        html_parts: list[str] = []
        text_parts: list[str] = []
        _walk(m.get("payload", {}), html_parts, text_parts)
        return {"id": m.get("id"), "sender": headers.get("from", ""), "subject": headers.get("subject", ""),
                "date": headers.get("date"), "html": "\n".join(html_parts) or None, "text": "\n".join(text_parts) or None}


def _walk(part: dict, html_parts: list[str], text_parts: list[str], depth: int = 0) -> None:
    if depth > 8:
        return
    mime = part.get("mimeType", "")
    data = part.get("body", {}).get("data")
    if data and mime in ("text/html", "text/plain"):
        decoded = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")
        (html_parts if mime == "text/html" else text_parts).append(decoded[:2_000_000])
    for child in part.get("parts", []) or []:
        _walk(child, html_parts, text_parts, depth + 1)


def _json(raw: bytes) -> dict:
    try:
        v = json.loads(raw.decode("utf-8") or "{}")
        return v if isinstance(v, dict) else {}
    except (ValueError, UnicodeDecodeError):
        return {}


def _email_from_id_token(id_token: str | None) -> str | None:
    """Reads the email claim from Google's id_token. It came straight from Google's token endpoint over TLS
    in this same exchange, so the signature isn't re-verified here."""
    if not id_token or id_token.count(".") != 2:
        return None
    payload = id_token.split(".")[1]
    try:
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))).get("email")
    except (ValueError, UnicodeDecodeError):
        return None
