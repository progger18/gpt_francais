#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
if [[ ! -f .env ]]; then echo "Missing .env" >&2; exit 1; fi
set -a
# .env must contain shell-compatible KEY=value lines; do not place spaces around '='.
source .env
set +a

BACKUP_DIR="${BACKUP_DIR:-$PWD/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
FILE="$BACKUP_DIR/francais-${STAMP}.dump"

docker compose exec -T db pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB" > "$FILE"
find "$BACKUP_DIR" -type f -name 'francais-*.dump' -mtime "+$RETENTION_DAYS" -delete

echo "Backup created: $FILE"
