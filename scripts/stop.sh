#!/usr/bin/env bash
# Stop CareerPilot. Containers are stopped, not removed: your data is kept and the next start is quick.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose stop
echo "CareerPilot stopped. Your data is kept."
