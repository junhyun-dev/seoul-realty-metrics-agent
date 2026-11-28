#!/usr/bin/env bash
# PostGIS 컨테이너 켜기 — 데이터 폴더를 읽기 전용으로 /data에 붙여요. 비밀번호는 ~/.secrets에서만 읽어요.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
if docker ps --format '{{.Names}}' | grep -qx realty-pg; then echo "이미 켜져 있어요"; exit 0; fi
if docker ps -a --format '{{.Names}}' | grep -qx realty-pg; then docker start realty-pg >/dev/null; else
  POSTGRES_PASSWORD="$(cat "$HOME/.secrets/realty_pg_password")" docker run -d --name realty-pg \
    -e POSTGRES_PASSWORD -e POSTGRES_DB=realty -p 127.0.0.1:5434:5432 \
    -v realty-pg:/var/lib/postgresql/data -v "$HERE/../data:/data:ro" --memory 1500m \
    postgis/postgis:16-3.5-alpine >/dev/null
fi
for i in $(seq 1 30); do docker exec realty-pg psql -U postgres -d realty -tAc "select 1" >/dev/null 2>&1 && { echo "켜짐"; exit 0; }; sleep 1; done
echo "켜지지 않음" >&2; exit 1
