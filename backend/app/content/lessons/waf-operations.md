---
title: WAF operations
summary: Running a WAF day to day — onboarding a site, alert-to-deny rollout, reading security events, tuning false positives, rate limiting, virtual patching during a new CVE, and reporting.
minutes: 60
match: WAF operations | WAF
---

## Why it matters

Deploying a WAF is a project; operating it is a daily job. Real WAF work is mostly reading security events, separating attacks from false positives, writing narrow exceptions, responding to new vulnerabilities and keeping the policy healthy as applications change. This lesson builds on the "WAF and OWASP Top 10" lesson.

## The operating cycle

```text
 Onboard site ──> Policy in ALERT mode ──> Review events (1–2 weeks of real traffic)
       ^                                         │
       │                                         v
 Re-review after app changes <── Monitor <── Tune exceptions ──> Switch to DENY ──> Monitor
                                                                     │
                                         New CVE? ──> virtual patch rule (alert, then deny)
```

## Onboarding a site

1. Inventory the hostnames, paths, APIs, login and checkout flows, file uploads and third-party callbacks (payment webhooks!).
2. Make sure the WAF sees the **real client IP** (behind a CDN or load balancer) and that the origin accepts traffic **only** from the CDN/WAF.
3. Start with the vendor's managed rule sets (or the OWASP Core Rule Set) in **alert/monitor** mode, plus basic rate limits on sensitive endpoints such as `/login`.
4. Agree an owner on the application team to confirm what's legitimate traffic.

## Reading a security event

A typical event record contains:

```text
 time        2026-12-11T09:14:22Z          action     alert (would deny)
 client_ip   198.51.100.23 (geo: NL)       rule       942100  SQL Injection attack detected via libinjection
 host        shop.example.com              matched    ARGS:q = "1' OR '1'='1"
 request     GET /search?q=1'%20OR%20'1'='1    user-agent  sqlmap/1.8
 reference   18.6f7b2d17.1733900000.abc123  anomaly score 15 (threshold 5)
```

Ask:

- **What matched, where?** Parameter, header, cookie or body — and is the matched data obviously malicious?
- **Who sent it?** One IP or many; a known scanner user-agent; a reputation hit; a logged-in customer?
- **Is it legitimate application behaviour?** A CMS editor posting HTML, a search box receiving punctuation, a JSON API body tripping SQL rules?

| Signal | Probably an attack | Probably a false positive |
| --- | --- | --- |
| Payload | Classic strings (`UNION SELECT`, `<script>`, `../`, `${jndi:`) | Normal text that happens to contain quotes, SQL words or HTML |
| Source | Scanner user-agents, hosting/VPN IPs, many paths probed fast | Your customers, office IPs, a partner integration |
| Spread | Hits random endpoints | Always the same endpoint and parameter |
| Business | No valid session | Logged-in users completing normal tasks |

## Tuning false positives

Make the **narrowest** exception that fixes the problem:

```text
 Too broad:  disable "SQL injection" rule group for the whole site
 Better:     exclude rule 942100 for the whole /cms/* path
 Best:       exclude rule 942100 for parameter ARGS:body on POST /cms/articles only
```

Then document it — who asked, why, evidence, date, review date — and test it in alert mode or staging first. Revisit exceptions periodically; applications change.

## Rate limiting and bots

- Rate-limit by client IP (or session/API key) on login, password reset, search and expensive APIs; return **429** with `Retry-After`.
- Watch for credential stuffing: many logins, many usernames, low success rate, often from many IPs — bot management and client reputation help more than simple IP limits.
- Allow known-good bots (search engines, monitoring) explicitly and verify them; user-agents can be faked.

## Virtual patching during a new CVE

When a critical vulnerability is announced in software you run:

1. Confirm exposure: which hosts run the affected component and version?
2. Check whether your vendor has released a managed rule; enable it in **alert** mode first if possible to check for false positives, then **deny**.
3. If no rule exists yet, write a narrow custom rule for the exploit pattern (path, parameter, payload signature).
4. Search past logs for exploitation attempts **before** the rule existed.
5. Keep the rule until the application is patched, then review it.

## Reporting

Useful weekly WAF metrics: blocked vs allowed requests per site, top triggered rules, top attacking IPs/ASNs/countries, false positives fixed, exceptions added or removed, rate-limit triggers, and coverage (which hostnames are protected and in which mode). Never share event data containing customers' personal data outside the team.

## Commands to try

Practise event analysis on a local ModSecurity/CRS container (from the WAF and OWASP lesson):

```bash
docker run -d --name waf -p 8081:8080 -e BACKEND=http://example.com owasp/modsecurity-crs:nginx-alpine
sleep 5
# A "false positive": an ordinary search containing an apostrophe and SQL-ish words
curl -s -o /dev/null -w "%{http_code}\n" "http://localhost:8081/search?q=Rock%20'n'%20Roll%20select%20best%20albums"
# A real attack
curl -s -o /dev/null -w "%{http_code}\n" "http://localhost:8081/search?q=1'%20OR%20'1'='1"
# Which rules fired, and on what data?
docker logs waf 2>&1 | grep -oE '\[id "[0-9]+"\]|\[msg "[^"]+"\]|\[data "[^"]+"\]' | head -20
docker rm -f waf
```

Decide for each event: attack or false positive, and what the narrowest fix would be.

## Common mistakes

- Turning off whole rule groups to stop complaints.
- Exceptions with no documentation or review date, accumulating for years.
- Not checking logs for exploitation that happened before a virtual patch.
- Rate limits keyed on the CDN's IP instead of the real client IP, blocking everyone at once.
- WAF in deny mode on a payment callback nobody remembered to whitelist.

## Self-check quiz

**Q1. A WAF blocks your CMS editors every time they save an article containing HTML. What's the best fix?**

> **Answer:** A narrow exception: exclude the specific XSS rule(s) only for the article-body parameter on the CMS save endpoint (ideally only for authenticated editor sessions), documented and tested — not disabling XSS protection site-wide.

**Q2. What would make you think an event is a real attack rather than a false positive?**

> **Answer:** A classic exploit payload, a scanner user-agent, a hosting/VPN source IP, many different paths probed rapidly, and no valid user session.

**Q3. A critical CVE is announced for a framework you use. What does the WAF team do first?**

> **Answer:** Confirm which applications are exposed, enable or create a virtual-patch rule (alert briefly if possible, then deny), search historical logs for prior exploitation attempts, and track the application patch.

**Q4. Why must the WAF see the real client IP?**

> **Answer:** Rate limits, IP reputation, geo rules and investigations all depend on it; behind a CDN or LB without forwarded IP handling, every request appears to come from the proxy.

**Q5. What information should accompany every WAF exception?**

> **Answer:** Who requested it, why, the evidence it's legitimate traffic, exactly what it covers (rule, path, parameter), when it was added and when it should be reviewed.

## Interview questions

**Walk me through how you would onboard a new application onto a WAF.**

> **Answer:** Inventory hostnames, endpoints and critical flows; make sure real client IPs are passed and the origin only accepts WAF/CDN traffic; enable managed rules in alert mode with rate limits on sensitive endpoints; review a week or two of events with the app team; add narrow, documented exceptions for false positives; switch to deny in stages, starting with the highest-confidence attack groups; and monitor closely after each change.

**How do you tell a false positive from a true attack?**

> **Answer:** Look at the matched data and location, the client (IP reputation, user-agent, session, behaviour across requests) and whether it matches normal application behaviour confirmed with the app owner. Attacks show exploit payloads, scanning patterns and no legitimate session; false positives repeat on the same endpoint and parameter from real users doing normal tasks.

**What's virtual patching and when is it appropriate?**

> **Answer:** Blocking exploitation of a specific known vulnerability at the WAF before the application is patched. It's appropriate as a fast, temporary protection during the patch window or for systems that can't be patched quickly, but it's not a substitute for fixing the vulnerable code.

**How would you protect a login page from credential stuffing?**

> **Answer:** Rate limits per IP and per account, bot management and client reputation to detect automation from many IPs, challenges for suspicious clients, monitoring of login success ratios and alerts on spikes, and on the application side MFA, breached-password checks and generic error messages.
