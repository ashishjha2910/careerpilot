---
title: Python for security automation
summary: Using Python to automate security work — parsing logs into alerts, checking TLS certificates and DNS at scale, querying threat-intelligence and platform APIs safely, and writing tools that are secure themselves.
minutes: 60
match: Python for security automation | Automation
---

## Why it matters

Security teams drown in repetitive work: reading logs, checking certificates, enriching IP addresses, auditing configurations. Python turns hours of manual checks into minutes and makes them repeatable. This lesson builds on the Python fundamentals, REST API and logging lessons with security-specific tasks.

## Typical security automation tasks

| Task | Python tools |
| --- | --- |
| Detect brute force or scanning in logs | `re`, `collections.Counter`, `datetime` |
| Check TLS certificate expiry and protocol support | `ssl`, `socket` |
| Audit DNS (dangling CNAMEs, missing CAA, SPF/DMARC) | `dnspython` |
| Enrich IPs and domains (reputation, ASN, geo) | `requests` against threat-intel APIs |
| Audit cloud/CDN configuration via APIs | `boto3`, vendor SDKs, `requests` |
| Compare current state to a baseline and alert | `json`, `hashlib`, diffing |

## Example 1: detect SSH brute force from auth logs

```python
import re
from collections import Counter, defaultdict

FAILED = re.compile(r"Failed password for (?:invalid user )?(\S+) from (\d{1,3}(?:\.\d{1,3}){3})")
ACCEPTED = re.compile(r"Accepted \S+ for (\S+) from (\d{1,3}(?:\.\d{1,3}){3})")

failures, users_tried, accepted = Counter(), defaultdict(set), []
with open("auth.log", encoding="utf-8", errors="replace") as f:
    for line in f:
        if m := FAILED.search(line):
            user, ip = m.groups()
            failures[ip] += 1
            users_tried[ip].add(user)
        elif m := ACCEPTED.search(line):
            accepted.append(m.groups())

for ip, count in failures.most_common():
    if count >= 10:
        print(f"ALERT brute force: {ip} {count} failures, {len(users_tried[ip])} usernames")
for user, ip in accepted:
    if failures[ip] >= 10:
        print(f"CRITICAL possible compromise: {user} logged in from {ip} after {failures[ip]} failures")
```

## Example 2: certificate expiry checker

```python
import socket, ssl
from datetime import datetime, timezone

def cert_days_left(host: str, port: int = 443, timeout: float = 5.0) -> int:
    ctx = ssl.create_default_context()                      # verifies the chain and hostname
    with socket.create_connection((host, port), timeout=timeout) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as tls:   # server_hostname = SNI
            not_after = tls.getpeercert()["notAfter"]          # e.g. 'Mar  5 12:00:00 2027 GMT'
    expires = datetime.fromtimestamp(ssl.cert_time_to_seconds(not_after), tz=timezone.utc)
    return (expires - datetime.now(timezone.utc)).days

for host in ["example.com", "github.com"]:
    try:
        days = cert_days_left(host)
        print(f"{'WARN' if days < 21 else 'OK  '} {host}: {days} days left")
    except (ssl.SSLError, OSError) as e:
        print(f"FAIL {host}: {e}")                             # expired, wrong name, unreachable…
```

## Example 3: DNS hygiene checks

```python
import dns.resolver

def records(name, rtype):
    try:
        return [r.to_text() for r in dns.resolver.resolve(name, rtype, lifetime=5)]
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.NoNameservers):
        return []

domain = "example.com"
print("CAA:  ", records(domain, "CAA") or "MISSING (any CA may issue certificates)")
print("SPF:  ", [t for t in records(domain, "TXT") if "v=spf1" in t] or "MISSING")
print("DMARC:", records(f"_dmarc.{domain}", "TXT") or "MISSING")
```

A **dangling CNAME** — a record pointing at a deleted cloud resource or CDN hostname — can let an attacker claim that resource and serve content on your subdomain (**subdomain takeover**). Automated checks for CNAME targets that no longer resolve catch these.

## Writing security tools that are secure themselves

- **Secrets** from environment variables or a vault; never in code, logs or Git.
- **Timeouts** on every network call; limited, backed-off retries.
- **Never `shell=True` with untrusted input**; pass argument lists to `subprocess.run`.
- **Don't disable TLS verification** (`verify=False`) to "make it work".
- **Validate inputs** (hostnames, IPs with `ipaddress`); don't let a tool fetch arbitrary URLs from untrusted input (SSRF).
- **Least privilege**: read-only API credentials for audit tools.
- **Authorisation**: only scan systems you own or are explicitly permitted to test. Unauthorised scanning can be illegal.
- **Output**: structured (JSON/CSV) for other tools, and a clear exit code for schedulers and CI.

## Commands to try

```bash
cd ~/py-lab && source .venv/bin/activate && pip install dnspython
# Make a sample auth log to practise on (no real server needed)
python3 - <<'EOF'
import random
lines = []
for i in range(40):
    lines.append(f"Dec 11 02:{i:02d}:01 web1 sshd[1{i}]: Failed password for invalid user admin{i%5} from 203.0.113.66 port {40000+i} ssh2")
lines.append("Dec 11 02:41:10 web1 sshd[2001]: Accepted password for deploy from 203.0.113.66 port 41001 ssh2")
lines.append("Dec 11 08:12:44 web1 sshd[2050]: Accepted publickey for ashish from 198.51.100.7 port 51515 ssh2")
open("auth.log", "w").write("\n".join(lines) + "\n")
EOF
# Save Example 1 as brute.py and Example 2 as certs.py, then:
python3 brute.py
python3 certs.py
```

Turn these into one tool with `argparse`, JSON output, logging and tests, and you have a strong portfolio project for security roles.

## Common mistakes

- Regexes that miss variants ("invalid user" lines, IPv6 addresses) — test against real samples.
- Running scans against third-party systems without permission.
- `verify=False` and hard-coded API keys in security tooling.
- Alert scripts that print but never exit non-zero, so nothing notices failures.

## Self-check quiz

**Q1. Why pass `server_hostname=host` when wrapping a socket with TLS?**

> **Answer:** It sends SNI so the server presents the right certificate, and lets Python verify that the certificate matches that hostname.

**Q2. What is a dangling CNAME and why is it dangerous?**

> **Answer:** A DNS CNAME that points to a resource (cloud bucket, app or CDN hostname) that no longer exists. An attacker who claims that resource can serve content on your subdomain — a subdomain takeover.

**Q3. Why is `verify=False` in `requests` a bad idea in a security tool?**

> **Answer:** It disables certificate verification, so the tool can be silently intercepted (man-in-the-middle) and will happily report results from an impostor.

**Q4. A successful login from an IP that just failed 40 times. Why is that the highest-priority finding?**

> **Answer:** It suggests a brute-force attack succeeded — the attacker now has valid access — so it needs immediate incident response, not just blocking.

**Q5. What should you confirm before running a scanning script against a set of domains?**

> **Answer:** That you own them or have explicit written permission to test them, and that the scan's intensity won't harm the targets.

## Interview questions

**Give an example of something you automated in Python that improved security or operations.**

> **Answer:** Describe a real case with STAR — for example automated DNS and CNAME checks across thousands of certificate domains, classifying each by resolution state and validating against dig, which replaced manual checking and surfaced domains needing attention. Mention reliability details (retries, timeouts, validation) and the result.

**How would you build a tool to monitor certificate expiry for hundreds of domains?**

> **Answer:** Read the domain list from a file or inventory API, connect concurrently with a thread pool using TLS with SNI and full verification, record days to expiry, issuer and errors, store results (SQLite or CSV), alert on thresholds such as 30, 14 and 7 days and on verification failures, run on a schedule with logging and a non-zero exit on problems, and expose results on a dashboard.

**What security considerations apply to automation scripts themselves?**

> **Answer:** Secret handling (no hard-coded keys, least-privilege read-only credentials, secrets not logged), TLS verification kept on, input validation, no shell injection, timeouts and safe retries, authorisation for anything that scans or changes systems, and code review plus secret scanning on the repository.

**How would you detect brute-force attempts from logs?**

> **Answer:** Parse authentication logs for failed-login events, count by source IP and target username over a time window, alert above a threshold, and escalate any successful login from an IP with many failures. In production I'd do this in a SIEM or log platform with the same logic, and correlate across hosts.
