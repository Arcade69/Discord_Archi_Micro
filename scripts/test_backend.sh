#!/usr/bin/env bash

set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
project_root="$(dirname "$script_dir")"

cd "$project_root"

bash scripts/test_core.sh

docker compose exec -T gateway python - < tests/backend/test_gateway.py
docker compose exec -T realtime python - < tests/backend/test_realtime.py

echo "OK: suites Core, Gateway et Realtime réussies."
