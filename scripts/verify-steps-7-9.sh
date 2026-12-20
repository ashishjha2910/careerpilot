#!/usr/bin/env bash
# One verification run for CareerPilot Steps 7–9. Run from the project folder in WSL:
#   bash verify-steps-7-9.sh
# It is non-destructive: it never deletes volumes or files and never runs restore. Tests use the separate
# jobpilot_test database. Everything is logged to verify-<timestamp>.log. Don't start a second run while one is active.
set -uo pipefail
cd "$(dirname "$0")"
LOG="verify-$(date +%Y%m%d-%H%M%S).log"
declare -a RESULTS=()

step() {  # step "Name" command...
  local name="$1"; shift
  printf '\n===== %s =====\n' "$name" | tee -a "$LOG"
  if "$@" >> "$LOG" 2>&1; then RESULTS+=("PASS  $name"); echo "PASS" | tee -a "$LOG"
  else RESULTS+=("FAIL  $name"); echo "FAIL (details in $LOG)" | tee -a "$LOG"; fi
}

wait_healthy() {
  for _ in $(seq 1 60); do
    if docker compose exec -T backend python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/v1/health').status==200 else 1)" 2>/dev/null; then return 0; fi
    sleep 2
  done
  return 1
}

check_revision() {
  local out; out="$(docker compose exec -T backend alembic current 2>&1)"; echo "$out"
  grep -q "0007_renumber_positions (head)" <<<"$out"
}

step "Containers up" docker compose up -d
# The backend applies migrations when it starts, so restart it to pick up 0005.
step "Restart backend (runs alembic upgrade head)" docker compose restart backend
step "API healthy" wait_healthy
step "Migration at head (0007_renumber_positions)" check_revision
step "Backend: new Step 7–8 tests" docker compose exec -T backend pytest -q -p no:cacheprovider \
  tests/unit/test_jobpilot_core.py tests/unit/test_jobpilot_schemas.py \
  tests/integration/test_jobpilot.py tests/integration/test_analytics.py tests/integration/test_schema.py tests/integration/test_health.py
step "Backend: full suite" docker compose exec -T backend pytest -q -p no:cacheprovider
step "Frontend: tests" docker compose exec -T frontend npm test
step "Frontend: typecheck" docker compose exec -T frontend npm run typecheck
step "Frontend: production build" docker compose exec -T frontend npm run build
step "Smoke test" bash scripts/smoke-test.sh
step "Backup script (creates backups/careerpilot-*.dump, read-only for the app)" bash scripts/backup.sh

printf '\n===== Summary =====\n' | tee -a "$LOG"
printf '%s\n' "${RESULTS[@]}" | tee -a "$LOG"
echo "Full log: $LOG"
