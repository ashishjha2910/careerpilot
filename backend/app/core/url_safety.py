"""SSRF protection for any URL the backend will fetch (job pages, manual URL import).

Rules: http/https only, default ports only (80/443), no credentials in the URL, and every IP
the hostname resolves to must be publicly routable. Callers must re-validate after redirects
(fetch with redirects disabled and validate each Location) and connect to a validated IP.

`resolve_public_url` + `pinned_request` do the last part: the connection goes to the exact IP that
passed the check (TLS still verifies the certificate against the hostname). Resolving the name a
second time at connect time would let a hostile DNS server answer with a private address
("DNS rebinding").
"""

from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
from collections.abc import Callable, Iterable
from urllib.parse import urlsplit

ALLOWED_SCHEMES = {"http", "https"}
ALLOWED_PORTS = {None, 80, 443}
MAX_URL_LENGTH = 2000

Resolver = Callable[[str], Iterable[str]]


class UnsafeURLError(ValueError):
    pass


def _default_resolver(host: str) -> list[str]:
    infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    return list({info[4][0] for info in infos})


def is_public_ip(ip: str) -> bool:
    addr = ipaddress.ip_address(ip.split("%", 1)[0])
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return addr.is_global and not (addr.is_multicast or addr.is_reserved or addr.is_loopback or addr.is_link_local)


def validate_public_url(url: str, resolver: Resolver = _default_resolver) -> str:
    """Return the URL unchanged if it is safe to fetch; raise UnsafeURLError otherwise."""
    return _check(url, resolver)[0]


def resolve_public_url(url: str, resolver: Resolver = _default_resolver) -> str:
    """Validate the URL and return the checked IP the caller must connect to (IPv4 preferred)."""
    _, addresses = _check(url, resolver)
    return sorted(addresses, key=lambda ip: ":" in ip)[0]


def _check(url: str, resolver: Resolver) -> tuple[str, list[str]]:
    if not url or len(url) > MAX_URL_LENGTH:
        raise UnsafeURLError("URL is empty or too long.")
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError as exc:
        raise UnsafeURLError("URL could not be parsed.") from exc
    if parts.scheme.lower() not in ALLOWED_SCHEMES:
        raise UnsafeURLError("Only http and https URLs are allowed.")
    if parts.username or parts.password:
        raise UnsafeURLError("URLs with embedded credentials are not allowed.")
    if port not in ALLOWED_PORTS:
        raise UnsafeURLError("Only the default web ports (80, 443) are allowed.")
    host = (parts.hostname or "").rstrip(".").lower()
    if not host:
        raise UnsafeURLError("URL has no host.")
    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local") or host.endswith(".internal"):
        raise UnsafeURLError("Local and internal hostnames are not allowed.")

    try:
        literal = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        literal = None
    if literal is not None:
        addresses = [str(literal)]
    else:
        try:
            addresses = list(resolver(host))
        except OSError as exc:
            raise UnsafeURLError("Host could not be resolved.") from exc
    if not addresses:
        raise UnsafeURLError("Host could not be resolved.")
    for ip in addresses:
        if not is_public_ip(ip):
            raise UnsafeURLError("URL resolves to a private, loopback or reserved address.")
    return url.strip(), addresses


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, ip: str, port: int, timeout: float):
        super().__init__(host, port, timeout=timeout)
        self._pinned_ip = ip

    def connect(self) -> None:
        self.sock = socket.create_connection((self._pinned_ip, self.port), self.timeout)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, ip: str, port: int, timeout: float):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self._pinned_ip = ip

    def connect(self) -> None:
        sock = socket.create_connection((self._pinned_ip, self.port), self.timeout)
        # Certificate and hostname are verified against the URL's host, not the IP.
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


def pinned_request(url: str, ip: str, *, method: str = "GET", headers: dict[str, str] | None = None,
                   timeout: float = 10, max_bytes: int = 2_000_001) -> tuple[int, dict[str, str], bytes]:
    """One HTTP request to `ip` for `url` (no redirects followed). Network failures raise OSError."""
    parts = urlsplit(url)
    https = parts.scheme.lower() == "https"
    host = parts.hostname or ""
    port = parts.port or (443 if https else 80)
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    conn_cls = _PinnedHTTPSConnection if https else _PinnedHTTPConnection
    conn = conn_cls(host, ip, port, timeout)
    try:
        conn.request(method, path, headers=dict(headers or {}))
        resp = conn.getresponse()
        body = b"" if method == "HEAD" else resp.read(max_bytes)
        return resp.status, {k.lower(): v for k, v in resp.getheaders()}, body
    except http.client.HTTPException as exc:
        raise OSError(f"bad HTTP response: {exc}") from exc
    finally:
        conn.close()
