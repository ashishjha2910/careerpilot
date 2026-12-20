---
title: Akamai fundamentals
summary: How Akamai delivery works in practice — properties, edge hostnames, rules, CP codes, staging and production, purging, debug headers, security products and Zero Trust access.
minutes: 75
match: Akamai fundamentals | Akamai
---

## Why it matters

Akamai is one of the largest CDN and security platforms, used by major media, banking and e-commerce companies. Akamai skills are niche and valued: few junior engineers can explain how a property is configured, tested on staging and activated, or how to read Akamai debug headers. This lesson uses only publicly documented concepts; never share your employer's configurations, hostnames or customer details outside work.

## The building blocks

```text
 www.example.com  --CNAME-->  www.example.com.edgekey.net   (edge hostname)
                                    |
                                    v  Akamai DNS maps the user to a nearby edge server
                             Edge server applies the PROPERTY configuration
                               - match rules (criteria) -> behaviors
                               - cache? which origin? which cache key? redirects? headers?
                               - security policy (App & API Protector, bot rules)
                                    |  cache miss
                                    v
                             Origin (your servers / cloud), optionally protected by Site Shield
```

| Concept | What it is |
| --- | --- |
| **Property** | A delivery configuration for one or more hostnames, managed in **Property Manager** (or via the Property API / Terraform). |
| **Hostnames and edge hostnames** | Your hostname (`www.example.com`) is CNAMEd to an Akamai **edge hostname**. Domains such as `edgesuite.net` are commonly used for standard delivery and `edgekey.net` for Enhanced TLS (HTTPS on Akamai's secure network). |
| **Rules: criteria and behaviors** | A rule tree. *Criteria* match requests (path, file extension, hostname, header, method); *behaviors* say what to do (Caching, Origin Server, CP Code, Modify Response Header, Redirect, Allow POST...). Rules are evaluated top to bottom; later matching rules can override earlier ones. |
| **CP code** | A content provider code: a numeric label for traffic, used for reporting, billing and purging by group. |
| **Versions** | Every edit creates a new property version. You can compare versions and roll back by activating an older one. |
| **Networks: staging and production** | You activate a version to **staging** first, test it, then activate the same version to **production**. |
| **Certificates** | Managed through Certificate Provisioning System (CPS): Akamai-managed certificates (DV) or your own (third-party). |

## Testing on staging before production

Staging uses the same configuration engine as production, but a separate set of edge servers. To test, point *your machine only* at a staging edge for that hostname:

```text
 Production edge hostname:  www.example.com.edgekey.net
 Staging edge hostname:     www.example.com.edgekey-staging.net   (edgesuite.net -> edgesuite-staging.net)
```

Resolve the staging hostname, then send requests to that IP while keeping the real Host header and SNI (with `curl --resolve` or a temporary hosts-file entry). Check the response, the cache behaviour and the logs, then activate to production. Remove the hosts entry when done.

## Debug (Pragma) headers

When troubleshooting, you can ask Akamai edges to add diagnostic headers by sending a `Pragma` request header:

```text
 Request:  Pragma: akamai-x-cache-on, akamai-x-cache-remote-on, akamai-x-check-cacheable, akamai-x-get-cache-key, akamai-x-get-true-cache-key, akamai-x-get-request-id

 Response headers you may see:
   X-Cache: TCP_HIT from a23-...deploy.akamaitechnologies.com     <- served from this edge's cache
   X-Cache: TCP_MISS from ...                                     <- fetched upstream
   X-Cache-Remote: TCP_HIT from ...                               <- hit at the parent tier
   X-Check-Cacheable: YES / NO                                    <- is this object cacheable by config?
   X-Cache-Key: S/L/1234/567890/1d/www.example.com/path/file.css  <- includes CP code and TTL
   X-Akamai-Request-ID: 1a2b3c4d                                  <- quote this when asking support
```

Common cache statuses: `TCP_HIT`, `TCP_MISS`, `TCP_REFRESH_HIT` (revalidated, unchanged), `TCP_REFRESH_MISS` (revalidated, changed), `TCP_MEM_HIT`. Some properties restrict these headers; your team's process decides who may use them.

### Akamai error pages

Akamai errors often show an "Access Denied" or error page with a **reference number** such as `Reference #18.6f7b2d17.1733900000.abc123`. That reference can be looked up (in Control Center's error translation tool or by support) to see what happened at the edge — for example an origin connection failure or a security-rule deny.

## Purging content

**Fast Purge** removes or refreshes cached content across the network, usually within seconds:

- by **URL**, by **CP code** or by **cache tag**;
- **invalidate** (mark stale, so the edge revalidates with the origin — gentler) or **delete** (remove completely).

Purge via Control Center, the Fast Purge API, or the Akamai CLI. Prefer URL or tag purges over whole CP codes to avoid an origin traffic spike.

## Automation: APIs and EdgeGrid

Almost everything in Control Center has an API. Requests are signed with **EdgeGrid** authentication, using API client credentials stored in a `~/.edgerc` file (host, client_token, client_secret, access_token). Treat `.edgerc` like a password: permissions 600, never committed to Git. Tools that use it include the Akamai CLI, the official Python/Go/Node libraries (`edgegrid-python`) and the Akamai Terraform provider.

## Security products (overview)

- **App & API Protector**: Akamai's WAF and API protection, with automatically tuned attack groups, rate controls, IP/geo controls, client reputation and bot visibility. Security configurations also follow a staging → production activation flow.
- **Bot Manager**: classifies and handles bots (allow, monitor, slow down, deny, challenge).
- **Site Shield**: gives you a list of Akamai IP ranges that will contact your origin, so the origin firewall can allow only those and attackers can't bypass the edge.
- **Prolexic**: DDoS protection for whole networks and data centres.

## Enterprise Application Access (EAA) — Zero Trust access

EAA gives employees access to internal applications **without a VPN**:

```text
 User's browser --HTTPS--> Akamai cloud (identity check: IdP / SSO, MFA, device posture, policy)
                                   ^
                                   |  outbound-only tunnel
                             EAA connector (VM/container inside the private network)
                                   |
                                   v
                             Internal app (e.g. http://10.0.5.20:8080)
```

- The **connector** sits inside the network and makes an outbound connection to Akamai, so no inbound firewall ports are opened.
- Each **application** is defined with its internal address, the connectors that can reach it, the identity provider and access rules.
- Users get only the applications they're authorised for — not the whole network as with a VPN.
- Operations work includes keeping connectors updated and healthy, checking connector-to-application mappings after changes, and verifying access after migrations.

## Commands to try

```bash
# Spot Akamai in public DNS: look for edgesuite.net / edgekey.net / akamaiedge.net in the chain
dig www.akamai.com +noall +answer

# Ask an Akamai-served site for debug headers (works only where Pragma debugging is allowed)
curl -sI https://www.akamai.com \
  -H "Pragma: akamai-x-cache-on, akamai-x-check-cacheable, akamai-x-get-cache-key, akamai-x-get-request-id" \
  | grep -iE '^x-(cache|check|akamai)'

# Test a hostname against the STAGING network (replace with a hostname you are authorised to test)
host=www.example.com
staging_ip=$(dig +short "$host.edgekey-staging.net" | grep -E '^[0-9.]+$' | head -1)
echo "staging IP: $staging_ip"
curl -sI "https://$host/" --resolve "$host:443:$staging_ip" -H "Pragma: akamai-x-cache-on"

# Akamai CLI (after setting up ~/.edgerc with API credentials your team approves)
#   akamai install purge
#   akamai purge invalidate https://www.example.com/css/site.css
```

## Common mistakes

- Activating straight to production without testing on staging.
- Forgetting that a CNAME change can take up to the old TTL to reach all users.
- Purging an entire CP code to fix one file.
- Leaving the origin open to the internet instead of restricting it to Site Shield / Akamai IPs.
- Committing `.edgerc` credentials, or sharing debug output containing internal hostnames outside the team.

## Self-check quiz

**Q1. What's the difference between a property's staging and production activation?**

> **Answer:** Both run the same configuration version, but staging activates it on a separate set of edge servers that only receive traffic you send there deliberately (by resolving the staging edge hostname). Production activation applies it to real user traffic. You test on staging first.

**Q2. In Property Manager, what are criteria and behaviors?**

> **Answer:** Criteria are the conditions that select requests (path, extension, hostname, header and so on); behaviors are the actions applied to matching requests, such as caching TTL, origin selection, CP code or header changes.

**Q3. You see `X-Cache: TCP_MISS` and `X-Check-Cacheable: NO`. What does it suggest?**

> **Answer:** The edge did not serve from cache and the configuration (or origin headers it honours) considers the object not cacheable, so every request goes to the origin. Check the caching behavior for that path and the origin's Cache-Control headers.

**Q4. What is a CP code used for?**

> **Answer:** It labels traffic for reporting and billing and lets you group content, for example to purge or analyse everything served under that code.

**Q5. Why does an EAA connector not need any inbound firewall ports?**

> **Answer:** It initiates an outbound connection to Akamai's cloud and receives user traffic through that tunnel, so the internal network never accepts inbound connections from the internet.

## Interview questions

**Walk me through putting a new website on Akamai.**

> **Answer:** Create or clone a property with the hostname, an edge hostname and a certificate (via CPS), configure rules: origin server, caching for static and dynamic paths, CP codes, HTTP-to-HTTPS redirect and security policy. Activate to staging and test by resolving the staging edge hostname with `curl --resolve` or a hosts entry, checking responses, caching via Pragma headers, and the WAF in alert mode. Then activate to production, lower the DNS TTL, change the hostname's CNAME to the edge hostname, monitor traffic and errors, and lock the origin down with Site Shield or IP allow-lists.

**Users report stale content after a release. What do you do?**

> **Answer:** Confirm with curl and Pragma headers which object is stale, its cache key and TTL, and whether it's stale at the edge, the parent tier or the browser. Purge the specific URLs or cache tags with Fast Purge (invalidate), verify the fresh version is served, and fix the root cause — for example use versioned asset names or shorter TTLs for HTML — so the next release doesn't need a purge.

**What is Zero Trust access, and how does Akamai EAA implement it?**

> **Answer:** Zero Trust means never trusting a user or device just because it's on the network: every request is authenticated and authorised against identity, device and policy, and users only reach the specific apps they need. EAA puts an identity-aware access proxy in Akamai's cloud, integrates with the identity provider for SSO and MFA, and reaches internal apps through outbound-only connectors, so there's no VPN and no network-level access.

**How would you troubleshoot an Akamai "Access Denied" page reported by a user?**

> **Answer:** Get the reference number, time and URL, and look it up (error translation or security event logs) to see whether it was a WAF rule, rate control, geo/IP block, bot action or an origin-side denial. If it's a false positive, add a narrow exception in the security configuration, test on staging, then activate to production.
