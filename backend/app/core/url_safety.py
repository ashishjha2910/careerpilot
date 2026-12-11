"""SSRF protection for any URL the backend will fetch (job pages, manual URL import).

Rules: http/https only, default ports only (80/443), no credentials in the URL, and every IP
the hostname resolves to must be publicly routable. Callers must re-validate after redirects
(fetch with redirects disabled and validate each Location) and connect to a validated IP.
"""

from __future__ import annotations

import ipaddress
import socket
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
    return url.strip()
