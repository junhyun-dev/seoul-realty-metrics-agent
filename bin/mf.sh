#!/usr/bin/env bash
# MetricFlow(지표 층) 부르기 — dbt.sh와 같이 비밀번호는 ~/.secrets에서 읽어 환경 변수로만 넘겨요.
# 예: bin/mf.sh query --metrics median_price_per_pyeong --group-by sgg__sgg_nm,metric_time__month
# DBT_TARGET=agent면 읽기 전용 agent_ro로 붙어요(에이전트의 지표 도구가 이렇게 불러요).
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
if [ "${DBT_TARGET:-local}" = "agent" ]; then
  export REALTY_AGENT_PASSWORD="$(cat "$HOME/.secrets/realty_agent_ro_password")"
else
  export REALTY_PG_PASSWORD="$(cat "$HOME/.secrets/realty_pg_password")"
fi
export DBT_PROFILES_DIR="$HERE/dbt_realty"
cd "$HERE/dbt_realty"
exec "$HERE/../.venv-dbt/bin/mf" "$@"
