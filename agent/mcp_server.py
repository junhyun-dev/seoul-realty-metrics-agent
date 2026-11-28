"""에이전트 도구(MCP 서버) — 같은 질문을 두 길로 답하게 하려고 도구 묶음을 둘로 나눠요.

  --toolset metrics   (나) 지표 층으로 묻기 — dbt-mcp의 시맨틱 레이어 도구 이름 · 인자를 따라요
                      list_metrics · get_dimensions · get_dimension_values · query_metrics
  --toolset sql       (가) 표 보고 SQL 쓰기 — get_tables · execute_sql

둘 다 DB에는 읽기 전용 사용자(agent_ro · sql/agent_role.sql)로만 붙어요. gold 표만 읽고, 쓰기는 거절되고, 20초에 끊겨요.
지표 층 질의는 bin/mf.sh(MetricFlow CLI)를 DBT_TARGET=agent로 불러요.

    ../.venv-agent/bin/python agent/mcp_server.py --toolset metrics
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from mcp.server.mcpserver import MCPServer

REPO = Path(__file__).resolve().parents[1]
TARGET = REPO / "dbt_realty/target"
MAX_ROWS = 200
GOLD_TABLES = ("fct_trade", "dim_sgg", "dim_admdong", "fct_store")


def _mf(*args: str) -> str:
    env = dict(os.environ, DBT_TARGET="agent")
    p = subprocess.run([str(REPO / "bin/mf.sh"), *args], capture_output=True, text=True, env=env, timeout=120)
    if p.returncode != 0:
        tail = (p.stderr or p.stdout).strip().splitlines()[-12:]
        raise RuntimeError("MetricFlow 오류:\n" + "\n".join(tail))
    return p.stdout


def _bullets(text: str) -> list[str]:
    return [ln.split("• ", 1)[1].strip() for ln in text.splitlines() if "• " in ln]


@lru_cache(maxsize=1)
def _semantic() -> dict:
    return json.loads((TARGET / "semantic_manifest.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _dim_desc() -> dict[str, str]:
    """「entity__dimension」 → 설명. 여러 번 건너는 이름(admdong__sgg__sgg_nm)은 끝 두 토막으로 찾아요."""
    out = {}
    for sm in _semantic()["semantic_models"]:
        ent = sm["primary_entity"] or next(e["name"] for e in sm["entities"] if e["type"] == "primary")
        for d in sm["dimensions"]:
            out[f"{ent}__{d['name']}"] = d.get("description") or ""
    return out


# ── (나) 지표 층 ──────────────────────────────────────────────

def list_metrics() -> str:
    """Lists every metric defined in the semantic layer with its label, type and description (what it counts and what it excludes).
    Call this first to find the metric that matches the question. If no metric matches, do not guess with another metric."""
    rows = []
    for m in sorted(_semantic()["metrics"], key=lambda x: x["name"]):
        rows.append(f"- {m['name']} ({m.get('label') or ''} · {m['type']}): {m.get('description') or ''}")
    return "\n".join(rows)


def get_dimensions(metrics: list[str]) -> str:
    """Lists the dimensions (and time dimension metric_time) that can be used to group or filter the given metrics, with descriptions.
    Use these exact names in query_metrics group_by and in where as {{ Dimension('<name>') }}."""
    names = _bullets(_mf("list", "dimensions", "--metrics", ",".join(metrics)))
    desc = _dim_desc()
    out = []
    for n in names:
        key = "__".join(n.split("__")[-2:]) if n.count("__") >= 2 else n
        d = desc.get(key, "")
        if n == "metric_time":
            d = "지표의 시간(거래는 계약일 · 가게는 받은 판 날짜). group_by에 metric_time__month · metric_time__quarter · metric_time__year처럼 단위를 붙여요"
        out.append(f"- {n}: {d}")
    return "\n".join(out)


def get_dimension_values(dimension: str, metrics: list[str]) -> str:
    """Returns the distinct values of one categorical dimension for the given metrics (e.g. district names, housing kinds).
    Use it to spell filter values exactly as stored."""
    vals = _bullets(_mf("list", "dimension-values", "--metrics", ",".join(metrics), "--dimension", dimension))
    return ", ".join(vals) if vals else "(값 없음)"


def query_metrics(metrics: list[str], group_by: list[str] | None = None, where: str | None = None,
                  start_time: str | None = None, end_time: str | None = None,
                  order_by: list[str] | None = None, limit: int | None = None) -> str:
    """Queries the semantic layer and returns a CSV table.

    - metrics: metric names from list_metrics.
    - group_by: dimension names from get_dimensions, e.g. ["sgg__sgg_nm", "metric_time__month"]. Time grains: metric_time__day|week|month|quarter|year.
    - where: SQL-like filter using {{ Dimension('<name>') }}, e.g. "{{ Dimension('sgg__sgg_nm') }} = '서초구' and {{ Dimension('trade__housing_kind') }} = '아파트'".
      Do NOT filter time in where — use start_time / end_time instead (a time filter in where also removes the previous period that month-over-month metrics need).
    - start_time / end_time: inclusive dates yyyy-mm-dd limiting metric_time, e.g. a month 2026-06 → start_time 2026-06-01, end_time 2026-06-30.
    - order_by: metric or group_by names; prefix with '-' for descending, e.g. ["-trade_count"].
    - limit: max rows.
    Ratios come back as fractions between 0 and 1. Money is in 만 원."""
    with tempfile.NamedTemporaryFile(suffix=".csv") as out:
        args = ["query", "--quiet", "--metrics", ",".join(metrics), "--csv", out.name]
        if group_by:
            args += ["--group-by", ",".join(group_by)]
        if where:
            args += ["--where", where]
        if start_time:
            args += ["--start-time", start_time]
        if end_time:
            args += ["--end-time", end_time]
        if order_by:
            args += ["--order", ",".join(order_by)]
        if limit:
            args += ["--limit", str(limit)]
        _mf(*args)
        rows = list(csv.reader(open(out.name, encoding="utf-8")))
    body = rows[: MAX_ROWS + 1]
    buf = io.StringIO()
    csv.writer(buf).writerows(body)
    more = f"\n(… {len(rows) - 1 - MAX_ROWS}행 더 있음 — group_by나 limit을 줄이세요)" if len(rows) - 1 > MAX_ROWS else ""
    return buf.getvalue() + more


# ── (가) 표 보고 SQL ──────────────────────────────────────────

@lru_cache(maxsize=1)
def _manifest() -> dict:
    return json.loads((TARGET / "manifest.json").read_text(encoding="utf-8"))


def _conn():
    import psycopg2
    pw = (Path.home() / ".secrets/realty_agent_ro_password").read_text().strip()
    return psycopg2.connect(host="127.0.0.1", port=5434, dbname="realty", user="agent_ro", password=pw)


def get_tables() -> str:
    """Describes the tables you can query (schema gold): what one row is, each column's type and meaning.
    Write PostgreSQL against these tables with execute_sql."""
    nodes = {n["name"]: n for n in _manifest()["nodes"].values() if n.get("resource_type") == "model"}
    c = _conn()
    try:
        with c.cursor() as cur:
            cur.execute("select table_name, column_name, data_type from information_schema.columns "
                        "where table_schema = 'gold' and table_name = any(%s) order by table_name, ordinal_position",
                        (list(GOLD_TABLES),))
            cols = cur.fetchall()
    finally:
        c.close()
    out = []
    for t in GOLD_TABLES:
        node = nodes.get(t, {})
        out.append(f"## gold.{t}\n{node.get('description', '')}")
        docs = {k: v.get("description", "") for k, v in node.get("columns", {}).items()}
        for tn, cn, dt in cols:
            if tn == t:
                out.append(f"- {cn} ({dt}){': ' + docs[cn] if docs.get(cn) else ''}")
    return "\n".join(out)


def execute_sql(sql: str) -> str:
    """Runs one read-only PostgreSQL query against the gold tables and returns a CSV table (max 200 rows).
    Only SELECT works; the connection is read-only and stops after 20 seconds."""
    c = None
    try:
        c = _conn()
        with c.cursor() as cur:
            cur.execute(sql)
            head = [d.name for d in cur.description] if cur.description else []
            rows = cur.fetchmany(MAX_ROWS + 1)
    except Exception as e:  # 모델이 고쳐 다시 부를 수 있게 오류 글을 돌려줘요
        return f"SQL 오류: {type(e).__name__}: {str(e).strip()[:800]}"
    finally:
        if c is not None:
            c.close()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(head)
    w.writerows(rows[:MAX_ROWS])
    return buf.getvalue() + ("\n(200행에서 끊음)" if len(rows) > MAX_ROWS else "")


def build(toolset: str) -> MCPServer:
    server = MCPServer(name="realty", instructions="서울 아파트 · 연립다세대 매매(2025-10 ~ 2026-09 계약)와 가게(2026-09-30) 자료에 답하는 도구예요.")
    fns = [list_metrics, get_dimensions, get_dimension_values, query_metrics] if toolset == "metrics" else [get_tables, execute_sql]
    for fn in fns:
        server.tool()(fn)
    return server


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--toolset", choices=["metrics", "sql"], required=True)
    build(ap.parse_args().toolset).run("stdio")
