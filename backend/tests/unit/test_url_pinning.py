"""The connection must go to the IP that passed the SSRF check (closes the DNS-rebinding window)."""

import http.server
import threading

import pytest

from app.core.link_check import check_link
from app.core.page_import import ImportBlocked, import_page
from app.core.url_safety import UnsafeURLError, is_public_ip, pinned_request, resolve_public_url

PUBLIC_IP = "93.184.215.14"
JD = "We are hiring a platform engineer to run Linux, Python and DNS automation for our edge network. " * 5
PAGE = f"<html><head><title>Engineer</title></head><body><p>{JD}</p></body></html>".encode()


def rebinding_resolver():
    """Public on the first lookup, loopback afterwards: what a hostile DNS server would do."""
    answers = iter([[PUBLIC_IP]])
    return lambda host: next(answers, ["127.0.0.1"])


def test_resolve_prefers_ipv4_and_rejects_private():
    assert resolve_public_url("https://a.example.com/", lambda h: ["2606:2800:220:1::1", PUBLIC_IP]) == PUBLIC_IP
    with pytest.raises(UnsafeURLError):
        resolve_public_url("https://a.example.com/", lambda h: [PUBLIC_IP, "10.0.0.5"])


def test_page_import_connects_only_to_checked_ips():
    seen = []

    def fetch(url, ip):
        seen.append(ip)
        if url.endswith("/robots.txt"):
            return 404, {}, b""
        return 200, {"content-type": "text/html"}, PAGE

    import_page("https://careers.acme.com/jobs/1", fetch=fetch, resolver=lambda h: [PUBLIC_IP])
    assert seen and all(ip == PUBLIC_IP for ip in seen)


def test_rebinding_dns_never_reaches_a_private_address():
    seen = []

    def fetch(url, ip):
        seen.append(ip)
        return 200, {"content-type": "text/html"}, PAGE

    with pytest.raises(ImportBlocked):
        import_page("https://careers.acme.com/jobs/1", fetch=fetch, resolver=rebinding_resolver())
    assert all(is_public_ip(ip) for ip in seen)


def test_link_check_passes_the_checked_ip():
    seen = []

    def fetch(url, method, ip):
        seen.append(ip)
        return 200, None

    assert check_link("https://docs.example.com/", fetch, lambda h: [PUBLIC_IP]).status == "ok"
    assert seen == [PUBLIC_IP]


class _Echo(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        body = f"{self.headers['Host']}|{self.path}".encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def test_pinned_request_connects_to_ip_but_keeps_the_host_header():
    server = http.server.HTTPServer(("127.0.0.1", 0), _Echo)
    port = server.server_address[1]
    threading.Thread(target=server.handle_request, daemon=True).start()
    try:
        # "jobs.example.test" does not resolve anywhere; the request only works because it goes to the pinned IP.
        status, _, body = pinned_request(f"http://jobs.example.test:{port}/open?id=7", "127.0.0.1", timeout=5)
    finally:
        server.server_close()
    assert status == 200
    assert body.decode() == f"jobs.example.test:{port}|/open?id=7"


def test_pinned_request_raises_oserror_when_nothing_listens():
    with pytest.raises(OSError):
        pinned_request("http://jobs.example.test:9/", "127.0.0.1", timeout=2)


def _self_signed(tmp_path, hostname):
    import datetime as dt

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostname)])
    now = dt.datetime.now(dt.UTC)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(minutes=5))
            .not_valid_after(now + dt.timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(hostname)]), critical=False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .sign(key, hashes.SHA256()))
    cert_file, key_file = tmp_path / "cert.pem", tmp_path / "key.pem"
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return cert_file, key_file


def test_pinned_https_still_verifies_the_certificate_hostname(tmp_path, monkeypatch):
    import ssl

    import app.core.url_safety as us

    cert_file, key_file = _self_signed(tmp_path, "jobs.example.test")
    server = http.server.HTTPServer(("127.0.0.1", 0), _Echo)
    server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_ctx.load_cert_chain(cert_file, key_file)
    server.socket = server_ctx.wrap_socket(server.socket, server_side=True)
    port = server.server_address[1]
    threading.Thread(target=lambda: [server.handle_request() for _ in range(2)], daemon=True).start()

    real = ssl.create_default_context
    monkeypatch.setattr(us.ssl, "create_default_context", lambda: real(cafile=str(cert_file)))
    try:
        status, _, body = pinned_request(f"https://jobs.example.test:{port}/x", "127.0.0.1", timeout=5)
        assert status == 200 and body.decode().startswith("jobs.example.test")
        with pytest.raises(OSError):  # same IP, but the certificate isn't for this name
            pinned_request(f"https://other.example.test:{port}/x", "127.0.0.1", timeout=5)
    finally:
        server.server_close()
