---
title: CDN architecture and caching
summary: How a CDN sits between users and your origin, how edge caching decides what to store and for how long, and how to read cache headers.
minutes: 75
match: CDN architecture and caching | CDN architecture | CDN
---

## Why it matters

A Content Delivery Network (CDN) serves your site from servers close to users, absorbs traffic spikes and attacks, and protects the origin. Most CDN tickets come down to one question: *was this response served from cache, and if not, why?*

## The architecture

```text
                     DNS: www.shop.com CNAME -> www.shop.com.cdn.net -> nearest edge IP
 User (Mumbai) ----> Edge server (Mumbai PoP) --cache MISS--> [Parent / shield tier] ----> Origin
                          |  cache HIT                          (optional: one big cache        (your servers,
                          v                                      in front of the origin)         cloud bucket, LB)
                     response in ~20 ms
```

- **PoP (point of presence)**: a data centre full of edge servers. Large CDNs have hundreds.
- **Edge server**: terminates the user's TCP/TLS connection, applies rules (caching, redirects, WAF), and serves from cache or fetches from upstream.
- **Origin**: the authoritative source of content.
- **Parent tier / origin shield**: a middle cache layer. Many edges ask one shield instead of all hitting the origin, so the origin sees far fewer requests.
- **Routing users to an edge**: either DNS (the CDN's DNS returns an edge near the user's resolver) or **anycast** (the same IP announced from every PoP; internet routing picks the nearest).

Benefits: lower latency, less origin load and bandwidth, DDoS absorption, TLS at the edge, and a place to run security (WAF, bot management) before traffic reaches you.

## How caching works

When a request arrives, the edge builds a **cache key** — by default roughly the hostname + path + query string — and looks it up.

- **HIT**: a fresh copy exists; serve it.
- **MISS**: no copy; fetch from upstream, maybe store it, then serve.
- **STALE / REVALIDATED**: a copy exists but has expired; the edge asks the origin "has it changed?" with `If-None-Match` (ETag) or `If-Modified-Since`. A `304 Not Modified` refreshes the copy without re-downloading it.

### Who decides how long? Cache headers

The origin controls caching through response headers, unless the CDN configuration overrides them.

```text
 Cache-Control: public, max-age=300, s-maxage=86400, stale-while-revalidate=60
                 |        |            |              |
                 |        |            |              +-- may serve stale for 60 s while refreshing in background
                 |        |            +-- shared caches (CDNs) may keep it 1 day
                 |        +-- browsers may keep it 5 minutes
                 +-- any cache may store it
```

| Directive | Meaning |
| --- | --- |
| `public` | Any cache may store it. |
| `private` | Only the user's browser may store it (personal pages). CDNs must not. |
| `no-store` | Nobody may store it (sensitive data). |
| `no-cache` | May be stored, but must be revalidated with the origin before each use. |
| `max-age=N` | Fresh for N seconds. |
| `s-maxage=N` | Like max-age, for shared caches only; overrides max-age there. |

Other headers that matter:

- **`ETag` / `Last-Modified`** — enable cheap revalidation.
- **`Age`** — how many seconds the response has been in cache. A growing `Age` across requests proves it's cached.
- **`Vary`** — adds request headers to the cache key, for example `Vary: Accept-Encoding` keeps gzip and brotli versions apart. `Vary: Cookie` or `Vary: User-Agent` can destroy your hit ratio, because nearly every user gets a different key.
- **`Set-Cookie`** — many CDNs refuse to cache responses that set cookies, to avoid leaking one user's session to another.

### What to cache

- **Static assets** (images, CSS, JS, fonts): cache for a long time and use **versioned file names** (`app.3f9a1c.js`). A new deploy produces a new name, so you never need to purge.
- **HTML pages**: short TTLs, or cache only for anonymous users.
- **APIs and personalised content**: usually not cached, or cached with very careful keys.

### Purging

When content must change before its TTL ends, you **purge** (invalidate) it at the CDN: by URL, by tag, or by a group such as a content code. Invalidation usually marks objects stale (next request revalidates); deletion removes them completely. Purging everything sends a flood of traffic to the origin at once — avoid it.

## Key metrics

- **Cache hit ratio (offload)**: share of requests or bytes served from cache. Static-heavy sites often reach 90%+.
- **Origin traffic and errors**: a sudden rise in origin requests after a deploy usually means something stopped being cacheable.
- **Edge vs origin response time**: tells you whether slowness is at the CDN or behind it.

## Commands to try

```bash
# Is the site behind a CDN? Look for a CNAME to a CDN hostname
dig www.cloudflare.com +noall +answer
dig www.microsoft.com +noall +answer

# Look at caching headers (run twice; watch Age grow or the cache status change to HIT)
curl -sI https://www.cloudflare.com | grep -iE 'cache-control|age|cf-cache-status|etag|vary'
curl -sI https://developer.mozilla.org/ | grep -iE 'cache-control|age|x-cache|etag|vary'

# Conditional request: send the ETag back and expect 304 Not Modified
url=https://developer.mozilla.org/
etag=$(curl -sI "$url" | awk -F': ' 'tolower($1)=="etag"{print $2}' | tr -d '\r')
curl -sI -H "If-None-Match: $etag" "$url" | head -1

# Compare timing: edge hit vs a cache-busting query string (often a miss)
for u in "$url" "$url?nocache=$RANDOM"; do curl -s -o /dev/null -w "%{http_code} ttfb=%{time_starttransfer}\n" "$u"; done
```

Header names for cache status differ by CDN: `X-Cache`, `CF-Cache-Status`, `X-Cache-Status`, `Age`. (Akamai's debug headers are covered in the Akamai lesson.)

## Common mistakes

- Origin sending `Cache-Control: private` or `Set-Cookie` on static files, so nothing is cached.
- Query strings with random values (tracking parameters) creating endless unique cache keys. Exclude or ignore them in the cache key.
- Caching personalised pages publicly and showing one user's data to another — a serious security incident.
- Purging the entire cache to fix one file.

## Self-check quiz

**Q1. What does `s-maxage=3600` do differently from `max-age=3600`?**

> **Answer:** `s-maxage` applies only to shared caches such as CDNs and overrides `max-age` there; browsers ignore it and use `max-age`.

**Q2. A response has `Age: 0` on every request and the CDN reports MISS each time. Name two likely causes.**

> **Answer:** The origin marks it uncacheable (`private`, `no-store`, `max-age=0` or a `Set-Cookie`), the CDN rule doesn't allow caching that path, or the cache key changes every time (random query string, `Vary` on a header that differs per user).

**Q3. What is an origin shield for?**

> **Answer:** It's an intermediate cache tier between edges and the origin, so cache misses from many edges are collapsed into requests from one place, reducing origin load and improving hit ratio.

**Q4. Why are versioned file names better than purging for static assets?**

> **Answer:** Each deploy creates new URLs, so browsers and the CDN fetch the new files immediately while old ones expire naturally. No purge is needed and there's no risk of users getting a mix of old and new files.

**Q5. What does a `304 Not Modified` mean?**

> **Answer:** The client or CDN asked whether its cached copy is still valid (with `If-None-Match` or `If-Modified-Since`), and the origin replied that it hasn't changed, so the cached copy can be reused without downloading the body again.

## Interview questions

**How does a CDN improve performance and security?**

> **Answer:** Performance: content is cached in PoPs close to users, TCP/TLS connections terminate nearby, and the CDN keeps warm connections to the origin, so latency drops and the origin handles far fewer requests. Security: the CDN absorbs volumetric DDoS, hides the origin IP, enforces TLS, and runs a WAF, rate limiting and bot management at the edge before traffic reaches the origin.

**A page is not being cached by the CDN. How do you troubleshoot?**

> **Answer:** Request it with `curl -sI` and the CDN's debug headers to see cache status, TTL and cache key. Check origin headers (`Cache-Control: private/no-store`, `Set-Cookie`, `Vary`), whether the CDN configuration marks that path cacheable or overrides headers, and whether the cache key includes values that change on every request. Fix the origin headers or the CDN rule, then re-test and confirm `Age` increases.

**What is a cache key, and why does it matter?**

> **Answer:** It's the identifier a cache uses to store and find a response, typically host + path + query string, plus anything added via `Vary` or CDN rules. Too broad a key can serve the wrong content (for example one language or user to another); too narrow a key (random query parameters, cookies) fragments the cache and kills the hit ratio.

**After a deploy, origin traffic doubled. What would you check?**

> **Answer:** Whether responses became uncacheable — new `Set-Cookie`, `Cache-Control: no-store` or `private`, a new `Vary` header — or whether URLs gained per-request query strings. I'd compare headers before and after, check CDN cache-status logs or reports for the paths with the most misses, and fix the headers or cache-key rules.
