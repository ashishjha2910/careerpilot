---
title: DNS
summary: How names become IP addresses, the record types you will use daily, TTLs and caching, and how to debug DNS with dig.
minutes: 60
match: DNS | Networking and DNS | Networking
---

## Why it matters

DNS is the first step of almost every connection, so it is the first suspect in almost every outage. For CDN work it matters even more: you put a website behind a CDN by changing DNS, usually with a CNAME that points your hostname at the CDN's hostname.

## How a lookup works

Your laptop does not know where `www.example.com` lives. It asks a **recursive resolver** (your ISP's, your company's, or a public one such as 1.1.1.1 or 8.8.8.8). The resolver does the legwork and caches the answer.

```text
 Laptop (stub resolver)
   |  "A record for www.example.com?"
   v
 Recursive resolver ------------------------------------------------------------+
   | 1. asks a ROOT server        -> "ask the .com servers at ..."               |
   | 2. asks a .com TLD server    -> "ask example.com's nameservers ns1/ns2"     |
   | 3. asks ns1.example.com      -> "www.example.com A 203.0.113.10, TTL 300"   |
   |    (the AUTHORITATIVE server: it owns the zone and gives the final answer)  |
   +---- caches the answer for TTL seconds, returns it to the laptop ------------+
```

Key terms:

- **Authoritative nameserver**: holds the real records for a zone (for example `example.com`). Its answers carry the `aa` (authoritative answer) flag.
- **Recursive resolver**: finds answers for clients and caches them.
- **Zone**: the set of records a nameserver is responsible for.
- **TTL (time to live)**: how many seconds a resolver may cache a record. A TTL of 300 means changes can take up to 5 minutes to be seen by clients who already cached the old value.

There is also caching in your OS and browser, which is why "it works for me but not for them" is common right after a change.

## Record types you must know

| Type | Purpose | Example |
| --- | --- | --- |
| A | Name → IPv4 address | `www  A  203.0.113.10` |
| AAAA | Name → IPv6 address | `www  AAAA  2001:db8::10` |
| CNAME | Name → another name (an alias) | `www  CNAME  www.example.com.edgekey.net.` |
| NS | Which servers are authoritative for the zone | `example.com  NS  ns1.provider.net.` |
| MX | Mail servers for the domain, with priority | `example.com  MX  10 mail.example.com.` |
| TXT | Free text: SPF, domain verification, DKIM | `example.com  TXT  "v=spf1 include:_spf.google.com ~all"` |
| SOA | Zone metadata: primary server, serial, negative-cache TTL | one per zone |
| CAA | Which certificate authorities may issue certificates for the domain | `example.com  CAA  0 issue "letsencrypt.org"` |
| PTR | Reverse lookup: IP → name | used by mail servers and logs |

Rules worth remembering:

- A **CNAME cannot sit at the zone apex** (`example.com` itself), because the apex must also hold NS and SOA records and a CNAME cannot coexist with other records. Providers offer workarounds called **ALIAS**, **ANAME** or **CNAME flattening**.
- A CNAME chain is followed until an A/AAAA record is reached. Long chains add lookup time.
- When a site is behind a CDN, `dig` usually shows your hostname → CNAME → the CDN's hostname → several A records that differ by location. That is normal: the CDN answers with an edge server near the resolver.

## Negative answers

- **NXDOMAIN**: the name does not exist at all.
- **NOERROR with no answer** (sometimes called NODATA): the name exists but has no record of the type you asked for (for example, no AAAA).
- **SERVFAIL**: the resolver could not get a valid answer, often because authoritative servers are unreachable or DNSSEC validation failed.

Negative answers are cached too, for a time set in the SOA record. Creating a record right after someone looked it up can therefore take a while to appear.

## Commands to try

```bash
# Basic lookups
dig example.com A +short
dig example.com AAAA +short
dig www.github.com CNAME +short
dig example.com MX +short
dig example.com NS +short
dig example.com TXT +short

# Full answer: look at status (NOERROR/NXDOMAIN/SERVFAIL), flags (aa = authoritative) and the TTL column
dig www.example.com

# Ask a specific resolver, to compare what different users see
dig @1.1.1.1 www.example.com +short
dig @8.8.8.8 www.example.com +short

# Ask the authoritative server directly, bypassing caches (first find it with NS)
dig @"$(dig example.com NS +short | head -1)" www.example.com

# Follow the whole delegation from the root, hop by hop
dig +trace www.example.com

# Reverse lookup
dig -x 8.8.8.8 +short

# See a CDN in action: hostname -> CNAME chain -> edge IPs
dig www.microsoft.com +noall +answer
```

`nslookup example.com` also works and is available on Windows, but `dig` shows much more detail.

## Common mistakes

- Changing a record and expecting the change instantly. Lower the TTL a day **before** a planned migration, make the change, then raise it again.
- Forgetting the trailing dot in zone files: `www.example.com.` is absolute, `www.example.com` (no dot) may get the zone name appended.
- Testing only from your own machine. Always compare at least one public resolver and the authoritative server.
- Pointing a CNAME at the apex, or adding a CNAME next to other records with the same name.

## Self-check quiz

**Q1. A record has TTL 3600. You change it at 10:00. When will every resolver have the new value?**

> **Answer:** By about 11:00 at the latest, for resolvers that cached the old value just before the change; others will see it sooner. Resolvers that did not have it cached see the new value immediately.

**Q2. Why can't you put a CNAME on `example.com` itself?**

> **Answer:** The zone apex must contain SOA and NS records, and a CNAME may not coexist with any other record for the same name. Providers offer ALIAS/ANAME or CNAME flattening instead.

**Q3. `dig` returns status NXDOMAIN. What does that mean, and how is it different from NOERROR with an empty answer?**

> **Answer:** NXDOMAIN means the name does not exist. NOERROR with no answer means the name exists but has no record of the requested type.

**Q4. You run `dig www.shop.com` and see a CNAME to `shop.com.cdn-provider.net` followed by A records. What does that tell you?**

> **Answer:** The site is delivered through a CDN: the hostname is an alias for the CDN's hostname, and the A records are the CDN edge servers chosen for your resolver's location.

**Q5. Which record type do certificate authorities check before issuing a certificate, and which is used to prove domain ownership for many services?**

> **Answer:** CAA records restrict which CAs may issue. TXT records are commonly used for domain verification (and SPF/DKIM).

## Interview questions

**What happens when you type a URL into a browser, from the DNS point of view?**

> **Answer:** The browser checks its own cache, then the OS cache and hosts file. If there is no answer, the stub resolver asks the configured recursive resolver. If that resolver has nothing cached, it asks a root server, which refers it to the TLD servers, which refer it to the domain's authoritative nameservers, which return the record. The resolver caches it for the TTL and returns it to the client, which then connects to the IP.

**Users in one region see the old website after a DNS change, others see the new one. Why?**

> **Answer:** Caching. Resolvers that fetched the record before the change keep it until the TTL expires, and different users use different resolvers. It can also happen when a CDN or GeoDNS returns different answers per region. I would check the TTL, query several public resolvers and the authoritative server directly, and confirm the authoritative answer is correct.

**How would you move a website to a CDN with minimal risk?**

> **Answer:** Configure and test the CDN first using its edge hostname or by overriding DNS locally (hosts file or `curl --resolve`). Lower the TTL on the existing record a day ahead. Then change the record to a CNAME pointing at the CDN hostname (ALIAS/flattening at the apex), monitor errors and traffic, and keep the old configuration ready to roll back until the old TTL has passed. Raise the TTL once it is stable.

**What does SERVFAIL usually indicate?**

> **Answer:** The recursive resolver could not obtain a valid answer: the authoritative servers were unreachable or timed out, the delegation is broken (for example, NS records pointing to servers that do not serve the zone), or DNSSEC validation failed.
