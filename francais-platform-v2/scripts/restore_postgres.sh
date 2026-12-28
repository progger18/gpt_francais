#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then echo "Usage: $0 path/to/backup.dump" >&2; exit 1; fi
cd "$(dirname "$0")/.."
set -a
source .env
set +a

if [[ ! -f "$1" ]]; then echo "Backup not found: $1" >&2; exit 1; fi
read -r -p "This will overwrite objects in database $POSTGRES_DB. Continue? [y/N] " answer
[[ "$answer" == "y" || "$answer" == "Y" ]] || exit 0

docker compose exec -T db pg_restore --clean --if-exists --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB" < "$1"
echo "Restore completed."
