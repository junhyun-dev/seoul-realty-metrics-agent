#!/usr/bin/env bash
# Airflow 부르기 — 이 폴더만 보는 AIRFLOW_HOME(SQLite) · 예제 DAG 끔
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
export AIRFLOW_HOME="$HERE/../airflow_home"
export AIRFLOW__CORE__DAGS_FOLDER="$HERE/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export PATH="$HERE/../.venv-airflow/bin:$PATH"
exec "$HERE/../.venv-airflow/bin/airflow" "$@"
