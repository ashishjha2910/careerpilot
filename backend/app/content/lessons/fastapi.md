---
title: FastAPI
summary: Building APIs in Python with FastAPI — path operations, Pydantic validation, dependency injection, status codes and errors, authentication, database sessions, testing and running in production.
minutes: 75
match: FastAPI
---

## Why it matters

FastAPI is one of the most popular Python web frameworks for APIs: type hints drive validation, serialisation and interactive documentation automatically. It's what CareerPilot's backend uses, so you can read real production-style code alongside this lesson.

## A first API

```python
# main.py
from fastapi import FastAPI

app = FastAPI(title="Domain Inventory", version="0.1.0")

@app.get("/health")
def health() -> dict:
    return {"status": "ok"}

@app.get("/domains/{domain_id}")
def get_domain(domain_id: int, include_records: bool = False) -> dict:
    # domain_id comes from the path (validated as int), include_records from ?include_records=true
    return {"id": domain_id, "include_records": include_records}
```

```bash
pip install "fastapi[standard]"
fastapi dev main.py          # or: uvicorn main:app --reload
# open http://127.0.0.1:8000/docs for interactive Swagger UI, generated from your code
```

Asking for `/domains/abc` returns **422** automatically, with a message saying `domain_id` must be an integer — you wrote no validation code.

## Pydantic models: validated input and output

```python
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

class DomainIn(BaseModel):
    model_config = ConfigDict(extra="forbid")          # reject unknown fields (stops mass assignment)
    name: str = Field(min_length=3, max_length=253, pattern=r"^[a-z0-9.-]+$")
    team: str = Field(min_length=2, max_length=50)

class DomainOut(BaseModel):
    id: int
    name: str
    team: str
    created_at: datetime

@app.post("/domains", response_model=DomainOut, status_code=201)
def create_domain(body: DomainIn) -> DomainOut:
    ...
```

- The request body is parsed and validated against `DomainIn`; invalid input gets a 422 with field-level errors.
- `response_model` filters the output to exactly the declared fields — internal fields (password hashes!) can't leak by accident.

## Errors and status codes

```python
from fastapi import HTTPException, status

@app.get("/domains/{domain_id}", response_model=DomainOut)
def read_domain(domain_id: int):
    domain = repo.get(domain_id)
    if domain is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Domain not found")
    return domain
```

For a consistent error format across the whole API, register exception handlers (`@app.exception_handler(...)`) that return one JSON shape — CareerPilot does this in `app/core/errors.py`.

## Dependency injection

`Depends` declares what an endpoint needs; FastAPI provides it per request. It's how you share database sessions, current-user lookup, settings and rate limits without globals.

```python
from typing import Annotated
from fastapi import Depends, Header
from sqlalchemy.orm import Session

def get_db():
    db = SessionLocal()
    try:
        yield db            # code after yield runs after the response: always close the session
    finally:
        db.close()

def current_user(authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = verify_token_and_load_user(authorization, db)    # raise HTTPException(401) if invalid
    return user

DB = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(current_user)]

@app.get("/me")
def me(user: CurrentUser):
    return {"email": user.email}
```

Dependencies can depend on other dependencies, and tests can override them (`app.dependency_overrides[get_db] = fake_db`).

## Project structure that scales

```text
 app/
   main.py            create the app, include routers, register error handlers
   api/v1/endpoints/  routers: one file per area (domains.py, auth.py)   ← thin: HTTP in, HTTP out
   schemas/           Pydantic request/response models
   services/          business logic                                    ← testable without HTTP
   repositories/      database queries
   database/          SQLAlchemy models, session; migrations with Alembic
   core/              config (pydantic-settings), security, errors, logging
 tests/
```

Use `APIRouter(prefix="/domains", tags=["domains"])` per area and `app.include_router(...)` in `main.py`.

## Security essentials

- **Passwords**: hash with a slow algorithm (bcrypt, scrypt, argon2) — never store or log plain text.
- **Auth**: OAuth2/JWT bearer tokens for APIs, or server-side sessions in HttpOnly cookies plus **CSRF tokens** for browser apps (CareerPilot's approach).
- **Authorisation**: filter every query by the current user's ownership; return 404 for other users' objects.
- **Validation**: strict models with `extra="forbid"`, length limits, and server-side checks for URLs (SSRF) and files.
- **CORS**: allow only your real frontend origins.
- **Config and secrets** from environment variables via `pydantic-settings`; refuse to start in production with default secrets.
- **Rate limiting** on login and expensive endpoints.

## Testing

```python
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}

def test_rejects_bad_id():
    assert client.get("/domains/not-a-number").status_code == 422
```

Run with `pytest`. Use a separate test database for integration tests (CareerPilot's `TEST_DATABASE_URL`) and dependency overrides for external services.

## Running in production

- Run with **uvicorn** (or gunicorn with uvicorn workers) behind a reverse proxy/load balancer that terminates TLS.
- Drop `--reload`; set workers per CPU; configure timeouts.
- Expose `/health` for load balancers; log structured JSON with request IDs.
- Package with Docker as a non-root user; apply database migrations as a deploy step.
- `def` endpoints run in a thread pool; use `async def` only when everything inside is non-blocking (async database driver, `httpx.AsyncClient`) — blocking calls inside `async def` stall the whole server.

## Commands to try

```bash
mkdir -p ~/fastapi-lab && cd ~/fastapi-lab && python3 -m venv .venv && source .venv/bin/activate
pip install "fastapi[standard]" pytest
# Build a small in-memory domain API: GET /domains, POST /domains (201), GET/DELETE /domains/{id} (404 when missing)
# using the DomainIn/DomainOut models above and a dict as storage. Then:
fastapi dev main.py &
curl -s -X POST localhost:8000/domains -H 'Content-Type: application/json' -d '{"name":"shop.example.com","team":"commerce"}'
curl -s -X POST localhost:8000/domains -H 'Content-Type: application/json' -d '{"name":"BAD NAME!","team":"x","is_admin":true}'   # 422 with reasons
curl -s localhost:8000/openapi.json | python3 -m json.tool | head -30
kill %1
# Then read real code: CareerPilot's backend/app/api/v1/endpoints/ and backend/tests/
```

## Common mistakes

- Returning ORM objects without a `response_model`, leaking internal fields.
- Blocking I/O (requests, time.sleep, sync DB drivers) inside `async def` endpoints.
- Business logic inside route functions, making it hard to test and reuse.
- Opening database sessions without closing them (use a `yield` dependency).
- `allow_origins=["*"]` with credentials enabled.

## Self-check quiz

**Q1. What happens if a client sends `"team": 123` to a model expecting a string, or an unknown field with `extra="forbid"`?**

> **Answer:** Pydantic validation fails and FastAPI returns 422 Unprocessable Entity with details of which fields are wrong (Pydantic v2 doesn't convert a number into a string field, and an unknown field is rejected).

**Q2. What does `response_model` protect against?**

> **Answer:** Accidentally returning fields that shouldn't be exposed; the response is filtered and validated against the declared model.

**Q3. Why use a `yield` dependency for database sessions?**

> **Answer:** The code after `yield` runs after the request finishes, so the session is always closed (or rolled back), even when an error occurs.

**Q4. When should an endpoint be `async def`?**

> **Answer:** When all I/O inside it is non-blocking (awaitable). If it calls blocking libraries, use plain `def` so FastAPI runs it in a thread pool.

**Q5. How do you replace a real dependency (database, external API) in tests?**

> **Answer:** With `app.dependency_overrides[real_dependency] = fake_dependency` before making requests with `TestClient`.

## Interview questions

**Why choose FastAPI?**

> **Answer:** It uses Python type hints for automatic request validation, serialisation and OpenAPI documentation, has a clean dependency-injection system, supports async when needed, performs well, and leads to less boilerplate and fewer validation bugs. The trade-off is that it's a framework you assemble (ORM, auth, migrations) rather than a batteries-included one like Django.

**How do you structure a FastAPI project for maintainability?**

> **Answer:** Thin routers per area that handle HTTP concerns, Pydantic schemas for input and output, a service layer for business logic, repositories for database access, central config and error handling, migrations with Alembic, and tests split into fast unit tests for services and integration tests against a real test database.

**How do you implement authentication and authorisation in FastAPI?**

> **Answer:** A dependency that validates the credential (bearer token or session cookie plus CSRF for browsers) and loads the user, raising 401 if invalid. Endpoints declare it with `Depends`. Authorisation happens in services by scoping queries to the user (ownership checks, returning 404 for others' objects) and role checks for privileged actions. Passwords are hashed with a slow algorithm and login is rate-limited.

**What does `Depends` do?**

> **Answer:** It declares that an endpoint (or another dependency) needs a value produced by a function — a database session, the current user, settings. FastAPI resolves the dependency tree per request, caches results within the request, runs teardown code after `yield`, and lets tests override any dependency.
