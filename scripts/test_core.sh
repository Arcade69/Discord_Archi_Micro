#!/usr/bin/env bash

set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
project_root="$(dirname "$script_dir")"

cd "$project_root"

if [[ ! -f .env ]]; then
    echo "ERREUR: fichier .env absent. Copiez .env.example vers .env puis renseignez les variables requises." >&2
    exit 1
fi

if ! docker compose config --quiet >/dev/null 2>&1; then
    echo "ERREUR: fichier .env incomplet. Renseignez POSTGRES_PASSWORD et toutes les variables VITE_FIREBASE_* requises." >&2
    exit 1
fi

if ! docker compose exec -T core python -c \
    "import urllib.request; urllib.request.urlopen('http://localhost:8000/health/ready', timeout=3)"; then
    echo "ERREUR: le conteneur core n'est pas prêt. Lancez d'abord: docker compose up --build -d" >&2
    exit 1
fi

docker compose exec -T \
    -e "KEEP_TEST_DATA=${KEEP_TEST_DATA:-0}" \
    core python - < scripts/test_core.py
