"""서울 실거래가 → PostGIS → dbt 세 층 → 행정동 지도 — 한 번에 도는 DAG(태스크 다섯).

fetch_rtms   실거래가 API 원본 XML 받기(최근 석 달은 해제 · 늦은 신고 때문에 다시 받음 · 재시도 2번)
load_bronze  파일을 고치지 않고 bronze 표로(PostgreSQL이 파일을 직접 읽음 · 다시 돌려도 같은 결과)
dbt_run      bronze → silver(형 바꾸기 · 행정동 붙이기) → gold(행정동마다 평당가 · 가게 수)
dbt_test     키 · 값 · 관계 · 공간 시험(하나라도 실패면 지도를 안 그림)
render_map   gold를 읽어 지도 SVG · PNG
"""
from datetime import datetime, timedelta
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

PIPE = Path(__file__).resolve().parents[1]
VENV_PY = PIPE.parent / ".venv-dbt/bin/python"

with DAG(
    dag_id="realty_seoul",
    description="서울 실거래가 → PostGIS → dbt → 행정동 지도",
    schedule="@monthly",
    start_date=datetime(2026, 11, 1),
    catchup=False,
    params={"start": "202510", "end": "202609", "refresh_from": "202607", "pick": "1165057000,1162062500,1150054000"},
    default_args={"retries": 0},
    tags=["realty"],
) as dag:
    fetch = BashOperator(
        task_id="fetch_rtms",
        bash_command=f"cd {PIPE} && python3 -B ingest/fetch_rtms.py {{{{ params.start }}}} {{{{ params.end }}}} "
                     f"--refresh-from {{{{ params.refresh_from }}}}",
        retries=2, retry_delay=timedelta(minutes=1))
    load = BashOperator(
        task_id="load_bronze",
        bash_command=f"docker exec -i realty-pg psql -U postgres -d realty -q -v ON_ERROR_STOP=1 < {PIPE}/sql/load_bronze.sql")
    # dbt build = 모델 하나를 만들고 바로 그 시험을 돌려요. 시험이 실패하면 그 아래 층 모델은 만들지 않아요(run 다 하고 test 하던 것을 바꿈 · 2026-11-28)
    build = BashOperator(task_id="dbt_build", bash_command=f"{PIPE}/bin/dbt.sh build")
    draw = BashOperator(
        task_id="render_map",
        bash_command=f"cd {PIPE} && {VENV_PY} map/render_map.py --pick {{{{ params.pick }}}}")
    fetch >> load >> build >> draw
