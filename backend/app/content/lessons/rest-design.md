---
title: HTTP and REST design
summary: Designing clean HTTP APIs — resources and URLs, methods and status codes, request/response shapes, pagination, filtering, versioning, errors, idempotency, authentication and API security.
minutes: 60
match: HTTP and REST design
---

## Why it matters

The automation you write consumes APIs, and backend work means building them. A well-designed API is predictable: once you've used one endpoint you can guess the rest. Poorly designed APIs cause bugs, security holes and endless support questions.

## Resources and URLs

Model **nouns** (resources), not verbs, and let the HTTP method be the verb.

```text
 Good                                   Avoid
 GET    /domains                        GET  /getAllDomains
 POST   /domains                        POST /createDomain
 GET    /domains/42                     GET  /domain?id=42&action=view
 PATCH  /domains/42                     POST /updateDomain
 DELETE /domains/42                     GET  /deleteDomain/42      (GET must never change data!)
 GET    /domains/42/records             nested resource: records of domain 42
 POST   /domains/42/actions/verify      an explicit action when no resource fits naturally
```

Conventions: plural nouns, lowercase with hyphens, IDs in the path, filters in the query string.

## Methods and status codes

| Method | Use | Typical success |
| --- | --- | --- |
| GET | Read | 200 OK |
| POST | Create (server assigns ID) or trigger an action | 201 Created + `Location` header (or 202 Accepted for async work) |
| PUT | Replace a resource entirely | 200 OK or 204 No Content |
| PATCH | Partially update | 200 OK |
| DELETE | Remove | 204 No Content |

Errors: **400** malformed input, **401** not authenticated, **403** authenticated but not allowed, **404** not found (also used instead of 403 to avoid revealing that something exists), **409** conflict (duplicate, version clash), **422** validation failed, **429** rate limited (with `Retry-After`), **500** unexpected server error, **503** temporarily unavailable.

## Request and response shapes

```http
POST /api/v1/domains HTTP/1.1
Content-Type: application/json
Authorization: Bearer eyJ...

{"name": "shop.example.com", "owner_team": "commerce"}
```

```http
HTTP/1.1 201 Created
Location: /api/v1/domains/42
Content-Type: application/json

{"id": 42, "name": "shop.example.com", "owner_team": "commerce", "created_at": "2026-12-11T09:30:00Z"}
```

- Use consistent field naming (`snake_case` or `camelCase`, not both), ISO 8601 timestamps in UTC, and explicit `null`s.
- Return the created/updated resource so clients don't need a second call.
- **Consistent errors** — one shape everywhere:

```json
{"error": {"code": "validation_error", "message": "Some fields are invalid.",
           "details": [{"field": "name", "message": "Must be a valid hostname."}]}}
```

## Collections: pagination, filtering, sorting

```text
 GET /api/v1/domains?status=active&team=commerce&sort=-created_at&limit=50&cursor=eyJpZCI6NDJ9
```

- Always paginate collections and cap `limit`.
- **Cursor pagination** (opaque `cursor`/`next` token) is stable when data changes; offset pagination is simpler but can skip or repeat items.
- Return the next cursor or link: `{"items": [...], "next_cursor": "..."}`.

## Versioning and compatibility

- Version in the URL (`/api/v1/`) or a header. Breaking changes (removing fields, changing types or meanings) need a new version; adding optional fields doesn't.
- Deprecate with notice and a sunset date.

## Idempotency and retries

Clients retry after timeouts. GET, PUT and DELETE are idempotent by design; POST isn't. For POSTs that must not happen twice (payments, orders), accept an **`Idempotency-Key`** header and return the original result for repeated keys.

## Authentication and API security

- **Authentication**: API keys for service-to-service, OAuth 2.0 / OIDC tokens (often JWTs) for users and delegated access, mutual TLS for high-trust links. Session cookies for browser apps need **CSRF** protection.
- **Authorisation on every request** — check that *this* user may access *this* object. Missing object-level checks (BOLA/IDOR) are the #1 risk in the **OWASP API Security Top 10**.
- **Validate input** strictly; reject unknown fields so clients can't set things they shouldn't (mass assignment).
- **Rate limit** and set request size limits; don't leak stack traces or internal details in errors.
- HTTPS only; never put secrets or personal data in URLs (they end up in logs).
- Document the API with **OpenAPI**; frameworks like FastAPI generate it automatically.

## Commands to try

Explore a well-designed public API with curl and see these patterns in practice:

```bash
curl -s https://api.github.com/repos/python/cpython | head -20                     # resource as JSON
curl -sI "https://api.github.com/repos/python/cpython/issues?per_page=5" | grep -iE '^(link|x-ratelimit)'   # pagination + rate limits
curl -s -o /dev/null -w "%{http_code}\n" https://api.github.com/repos/python/does-not-exist   # 404
curl -s https://api.github.com/repos/python/does-not-exist                          # error body shape
curl -s -X POST -o /dev/null -w "%{http_code}\n" https://api.github.com/user/repos  # 401 without auth
curl -s https://httpbin.org/anything -H "Idempotency-Key: 123" -d '{"a":1}' | head  # echo service to inspect requests
```

## Common mistakes

- Verbs in URLs and GET requests that change state.
- Returning 200 with `{"success": false}` instead of a real error status.
- Different error formats on different endpoints.
- Unpaginated list endpoints that time out as data grows.
- Checking "is the user logged in?" but not "does this user own object 42?".

## Self-check quiz

**Q1. Which methods are idempotent?**

> **Answer:** GET, HEAD, PUT, DELETE (and OPTIONS). POST is not; PATCH isn't guaranteed to be.

**Q2. What status code and header should a successful create return?**

> **Answer:** 201 Created with a `Location` header pointing at the new resource (usually also returning it in the body).

**Q3. What is BOLA/IDOR?**

> **Answer:** Broken Object Level Authorisation / Insecure Direct Object Reference: the API doesn't check that the caller is allowed to access the specific object ID requested, so changing an ID exposes other users' data.

**Q4. Why is cursor pagination preferred for large or changing datasets?**

> **Answer:** It continues from a stable position, so inserts or deletes between pages don't cause skipped or duplicated items, and it performs well at depth.

**Q5. When do you need a new API version?**

> **Answer:** For breaking changes, such as removing or renaming fields, changing types or meanings, or changing behaviour clients depend on. Adding optional fields or endpoints doesn't need one.

## Interview questions

**Design a REST API for managing DNS records.**

> **Answer:** Resources: `/zones` and `/zones/{zone_id}/records`. GET to list with pagination and filters (type, name), POST to create (201 + Location), GET/PATCH/DELETE on `/records/{id}`. Validate record types and values (for example no CNAME alongside other records at the same name), return 409 for conflicts and 422 for validation errors, require auth with per-zone authorisation, rate-limit, log changes for audit, version under `/api/v1`, and document with OpenAPI.

**What's the difference between PUT and PATCH?**

> **Answer:** PUT replaces the whole resource with the representation sent (missing fields are reset), and is idempotent. PATCH applies a partial change to specific fields.

**How do you secure an API?**

> **Answer:** HTTPS only; strong authentication (OAuth/OIDC or scoped API keys); authorisation on every object; strict input validation that rejects unknown fields; rate limits and size limits; safe error messages; secrets out of URLs and logs; logging and monitoring of auth failures; and testing against the OWASP API Security Top 10, often with an API gateway or WAF in front.

**How would you handle a client that retries a POST after a timeout?**

> **Answer:** Support an Idempotency-Key header: store the key with the result of the first request and return the same result for repeats, so the operation happens once. Alternatively design the operation as an idempotent PUT to a client-chosen ID.
