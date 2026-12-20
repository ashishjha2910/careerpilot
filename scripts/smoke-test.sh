#!/usr/bin/env bash
# Verifies the running stack end to end: backend health, database, and the frontend proxy to the backend.
set -euo pipefail

API=${API:-http://localhost:8000}
WEB=${WEB:-http://localhost:5173}
pass() { printf '  \033[32m✓\033[0m %s\n' "$1"; }
fail() { printf '  \033[31m✗\033[0m %s\n' "$1"; exit 1; }

echo "JobPilot smoke test"
body=$(curl -fsS "$API/api/v1/health") || fail "backend not reachable at $API"
echo "$body" | grep -q '"status":"ok"' && pass "backend healthy" || fail "backend degraded: $body"
echo "$body" | grep -q '"migration_revision":"0007_renumber_positions"' && pass "database migrated" || fail "migrations not applied: $body"

curl -fsS "$WEB/" | grep -q '<div id="root">' && pass "frontend serving at $WEB" || fail "frontend not reachable at $WEB"
proxied=$(curl -fsS "$WEB/api/v1/health") || fail "frontend -> backend proxy failed"
echo "$proxied" | grep -q '"status":"ok"' && pass "frontend -> backend proxy works" || fail "proxy returned: $proxied"

code=$(curl -s -o /dev/null -w '%{http_code}' "$API/api/v1/dashboard/summary")
[ "$code" = "401" ] && pass "protected routes require sign-in" || fail "dashboard returned $code without a session"
echo "All checks passed."
