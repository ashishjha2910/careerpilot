---
title: HTTP/HTTPS and TLS
summary: Requests, responses, status codes and headers, then how TLS encrypts the connection and how certificates prove a server's identity.
minutes: 75
match: HTTP/HTTPS and TLS | HTTP/HTTPS | HTTP
---

## Why it matters

CDNs, WAFs and load balancers all work at the HTTP layer, and most production incidents you will help with show up as an HTTP status code or a certificate error. Reading headers and status codes quickly, and knowing what a TLS handshake checks, is daily work.

## HTTP in one picture

HTTP is a text-based request/response protocol. The client sends a request; the server sends back a response.

```text
 REQUEST                                      RESPONSE
 GET /products?id=7 HTTP/1.1                  HTTP/1.1 200 OK
 Host: shop.example.com                       Content-Type: text/html; charset=utf-8
 User-Agent: curl/8.5.0                       Content-Length: 5120
 Accept: text/html                            Cache-Control: public, max-age=300
 Cookie: session=abc123                       Set-Cookie: theme=dark; Secure; HttpOnly
                                              <blank line>
 <blank line, then optional body>             <html>...</html>
```

### Methods

| Method | Meaning | Safe? | Idempotent? |
| --- | --- | --- | --- |
| GET | Read a resource | Yes | Yes |
| HEAD | Like GET, headers only | Yes | Yes |
| POST | Create / submit data | No | No |
| PUT | Replace a resource | No | Yes |
| PATCH | Partially update | No | Not necessarily |
| DELETE | Remove | No | Yes |
| OPTIONS | Ask what is allowed (used by CORS preflight) | Yes | Yes |

*Safe* = does not change data. *Idempotent* = sending it twice has the same effect as once.

### Status codes

- **2xx success**: 200 OK, 201 Created, 204 No Content.
- **3xx redirect**: 301 Moved Permanently, 302 Found (temporary), 304 Not Modified (use your cached copy), 307/308 (redirect keeping the method).
- **4xx client error**: 400 Bad Request, 401 Unauthorized (not logged in), 403 Forbidden (logged in or not, you are not allowed — **WAFs often return 403**), 404 Not Found, 405 Method Not Allowed, 429 Too Many Requests (rate limited).
- **5xx server error**: 500 Internal Server Error (app crashed), 502 Bad Gateway (a proxy/CDN got an invalid response from the origin), 503 Service Unavailable (overloaded or in maintenance), 504 Gateway Timeout (the proxy waited too long for the origin).

For CDN work, 502/503/504 almost always mean "the edge could not get a good answer from the origin": check origin health, firewall rules allowing the CDN's IPs, and origin TLS.

### Headers worth knowing

- `Host` — which site you want; one IP can host many sites.
- `Cache-Control`, `Expires`, `ETag`, `Last-Modified`, `Age`, `Vary` — caching (see the CDN lesson).
- `Location` — where a redirect points.
- `Set-Cookie` / `Cookie` — sessions. Flags: `Secure` (HTTPS only), `HttpOnly` (JavaScript cannot read it), `SameSite`.
- `Strict-Transport-Security` (HSTS) — tells browsers to use HTTPS only for this site.
- `X-Forwarded-For` — added by proxies and CDNs to pass the original client IP to the origin.

### HTTP versions

- **HTTP/1.1**: one request at a time per connection; browsers open several connections.
- **HTTP/2**: many requests multiplexed over one TCP connection, binary framing, header compression.
- **HTTP/3**: HTTP over QUIC (UDP), avoiding TCP head-of-line blocking; faster on lossy networks.

## HTTPS = HTTP inside TLS

TLS gives three things: **confidentiality** (encryption), **integrity** (tampering is detected) and **authentication** (you are really talking to `shop.example.com`).

### The TLS 1.3 handshake (simplified)

```text
 Client                                                   Server
   | -- ClientHello ------------------------------------->  |  TLS versions, cipher suites,
   |                                                        |  SNI = shop.example.com, key share
   | <-- ServerHello + key share ---------------------------|  both sides now derive session keys
   | <-- Certificate, CertificateVerify, Finished ----------|  (encrypted from here on)
   | -- Finished --------------------------------------->   |
   | ====== encrypted HTTP request / response ============  |
```

TLS 1.3 needs one round trip; TLS 1.2 needs two. TLS 1.0 and 1.1 are deprecated and should be disabled.

**SNI (Server Name Indication)** tells the server which hostname you want *before* encryption starts, so one IP (for example a CDN edge) can present the right certificate for thousands of sites. A request without SNI may get a default certificate and a name-mismatch error.

### Certificates and the chain of trust

A certificate binds a public key to one or more hostnames, and is signed by a **certificate authority (CA)**.

```text
 Root CA certificate         (pre-installed in the OS/browser trust store; self-signed)
      signs
 Intermediate CA certificate (sent by the server along with the leaf)
      signs
 Leaf / server certificate   (CN/SAN = shop.example.com, valid 2026-01-01 to 2026-04-01)
```

When the browser checks a certificate it verifies that:

1. the chain leads to a trusted root,
2. the hostname matches a **Subject Alternative Name (SAN)** entry (wildcards like `*.example.com` cover one level only),
3. today's date is within the validity period,
4. the certificate has not been revoked.

The classic production mistake is a server that sends the leaf but **not the intermediate**. Some browsers cope because they cached the intermediate earlier; other clients (curl, mobile apps, APIs) fail with "unable to get local issuer certificate".

## Commands to try

```bash
# Full request/response with headers, including the TLS handshake summary
curl -v https://example.com -o /dev/null

# Headers only
curl -sI https://example.com

# Follow redirects and show each hop's status line
curl -sIL http://github.com | grep -iE '^(HTTP|location)'

# Time each phase: DNS, TCP connect, TLS, first byte
curl -s -o /dev/null -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' https://example.com

# Show the certificate chain the server sends (note -servername = SNI)
openssl s_client -connect example.com:443 -servername example.com -showcerts </dev/null

# Just the subject, issuer, validity dates and SAN names of the leaf certificate
echo | openssl s_client -connect example.com:443 -servername example.com 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName

# Test which TLS versions are accepted (expect 1.0/1.1 to fail on a modern server)
openssl s_client -connect example.com:443 -servername example.com -tls1_2 </dev/null | grep -E 'Protocol|Cipher'
openssl s_client -connect example.com:443 -servername example.com -tls1_1 </dev/null 2>&1 | tail -3

# Send a request to a specific IP while keeping the right Host and SNI (useful to test one origin or edge)
curl -sI https://example.com --resolve example.com:443:203.0.113.10
```

## Common mistakes

- Reading 403 as "the server is broken". It usually means a WAF rule, IP allow-list or permission blocked the request on purpose.
- Missing intermediate certificate on the server.
- Certificates expiring because renewal was manual. Monitor expiry dates and automate renewal (ACME / Let's Encrypt, or the CDN's managed certificates).
- Testing an IP with `openssl s_client` without `-servername`, getting the default certificate, and concluding the certificate is wrong.

## Self-check quiz

**Q1. What is the difference between 502 and 504 when they come from a CDN?**

> **Answer:** 502 Bad Gateway means the CDN got an invalid response (or a connection/TLS failure) from the origin; 504 Gateway Timeout means the origin did not respond within the CDN's timeout.

**Q2. What does SNI do, and why do CDNs need it?**

> **Answer:** SNI sends the requested hostname in the ClientHello before encryption, so a server hosting many sites on one IP can present the matching certificate. CDN edges serve thousands of hostnames from shared IPs, so they depend on it.

**Q3. A certificate covers `*.example.com`. Is `api.eu.example.com` covered? Is `example.com`?**

> **Answer:** Neither. A wildcard covers exactly one label, so `api.example.com` is covered but `api.eu.example.com` is not, and the bare `example.com` needs its own SAN entry.

**Q4. Which is idempotent: POST or PUT?**

> **Answer:** PUT. Sending the same PUT twice leaves the resource in the same state; sending the same POST twice may create two resources.

**Q5. curl reports "unable to get local issuer certificate" but the site works in Chrome. What is the most likely cause?**

> **Answer:** The server is not sending the intermediate certificate. Chrome may have it cached or fetch it automatically; curl does not.

## Interview questions

**Explain the TLS handshake.**

> **Answer:** The client sends a ClientHello with supported versions and cipher suites, the SNI hostname and a key share. The server replies with a ServerHello choosing the parameters and its own key share, so both sides derive the same session keys (Diffie-Hellman). The server then sends its certificate chain and a signature proving it holds the private key, and both sides exchange Finished messages. In TLS 1.3 this takes one round trip, after which HTTP data is encrypted with symmetric keys.

**How do you troubleshoot an SSL/TLS certificate error reported by users?**

> **Answer:** Reproduce it with `openssl s_client -connect host:443 -servername host -showcerts` and `curl -v`. Check the hostname against the SAN list, the validity dates, whether the intermediate is sent, and which TLS versions and ciphers are offered. Confirm whether users hit a CDN edge or the origin (DNS), because the edge and origin may present different certificates. Then fix the specific cause: renew, reissue with the right SANs, add the chain, or update the CDN certificate.

**What is HSTS and why is it used?**

> **Answer:** HTTP Strict Transport Security is a response header telling the browser to use only HTTPS for the domain for a set time. It prevents SSL-stripping attacks where an attacker downgrades the first plain-HTTP request. It must be rolled out carefully, because browsers will refuse HTTP for that domain until it expires.

**What is the difference between 401 and 403?**

> **Answer:** 401 means the request lacks valid authentication, so the client should authenticate. 403 means the server understood who you are (or does not care) and refuses anyway — no permission, blocked by policy or a WAF.
