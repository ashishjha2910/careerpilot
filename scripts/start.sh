#!/usr/bin/env bash
# Start CareerPilot and wait until it is ready to use.
# Used by "Start CareerPilot.cmd" on Windows (through WSL); also works directly on Linux/macOS: bash scripts/start.sh
# Your data stays in the Docker volume; nothing is reset.
set -euo pipefail
cd "$(dirname "$0")/.."

say() { printf '%s\n' "$*"; }
WAIT_TRIES="${START_WAIT_TRIES:-120}"   # readiness checks, START_WAIT_PAUSE seconds apart (default 6 minutes)
WAIT_PAUSE="${START_WAIT_PAUSE:-3}"
docker_ready() { docker info >/dev/null 2>&1; }

if ! command -v docker >/dev/null 2>&1; then
  say "Docker isn't installed in this environment. Install Docker Desktop (with WSL integration) or Docker Engine in WSL."
  exit 1
fi

if ! docker_ready; then
  desktop="/mnt/c/Program Files/Docker/Docker/Docker Desktop.exe"
  if [ -f "$desktop" ]; then
    say "Starting Docker Desktop..."
    "$desktop" >/dev/null 2>&1 &
  elif [ -f /etc/init.d/docker ]; then
    say "Starting the Docker service (you may be asked for your Linux password)..."
    sudo service docker start >/dev/null
  fi
  for _ in $(seq 1 60); do docker_ready && break; sleep 2; done
  docker_ready || { say "Docker didn't start within 2 minutes. Start Docker yourself, then run this again."; exit 1; }
fi

say "Starting the database, backend and frontend..."
docker compose up -d >/dev/null

say "Waiting for CareerPilot to be ready (the first start after an update can take a few minutes)..."
backend_ok() {
  docker compose exec -T backend python -c \
    "import sys,urllib.request as u; sys.exit(0 if b'\"status\":\"ok\"' in u.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=3).read() else 1)" \
    >/dev/null 2>&1
}
frontend_ok() {
  docker compose exec -T frontend node -e \
    "fetch('http://127.0.0.1:5173').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))" >/dev/null 2>&1
}
for _ in $(seq 1 "$WAIT_TRIES"); do
  if backend_ok && frontend_ok; then
    say "CareerPilot is ready: http://localhost:5173"
    exit 0
  fi
  sleep "$WAIT_PAUSE"
done
say "CareerPilot didn't become ready in time. See what went wrong with: docker compose logs --tail 50"
exit 1
