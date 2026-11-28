#!/usr/bin/env bash
# dbt 부르기 — 비밀번호는 ~/.secrets에서 읽어 환경 변수로만 넘겨요.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
export REALTY_PG_PASSWORD="$(cat "$HOME/.secrets/realty_pg_password")"
export DBT_PROFILES_DIR="$HERE/dbt_realty"
cd "$HERE/dbt_realty"
exec "$HERE/../.venv-dbt/bin/dbt" "$@"
