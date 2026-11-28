"""도구 함수를 모델 없이 한 번씩 불러 봐요 — 꼴과 권한(읽기 전용)을 확인해요.

    ../.venv-agent/bin/python agent/smoke_tools.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mcp_server as s  # noqa: E402

print(s.list_metrics().splitlines()[0])
print(s.get_dimensions(["median_price_per_pyeong"]).splitlines()[:3])
print(s.get_dimension_values("sgg__sgg_nm", ["trade_count"])[:40])
print(s.query_metrics(["median_price_per_pyeong", "trade_count"], ["sgg__sgg_nm"],
                      "{{ Dimension('sgg__sgg_nm') }} = '서초구' and {{ Dimension('trade__housing_kind') }} = '아파트'",
                      "2026-06-01", "2026-06-30"))
print(s.query_metrics(["trade_count"], ["sgg__sgg_nm"], "{{ Dimension('trade__housing_kind') }} = '아파트'",
                      "2026-06-01", "2026-06-30", ["-trade_count"], 3))
print(s.get_tables().splitlines()[:4])
print(s.execute_sql("select count(*) from gold.fct_trade where not is_canceled"))
print(s.execute_sql("select count(*) from silver.slv_trade"))
print(s.execute_sql("delete from gold.fct_trade"))
