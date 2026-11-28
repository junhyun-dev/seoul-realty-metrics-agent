"""질문 하나를 에이전트에게 묻기 — Claude Code를 헤드리스(`claude -p`)로 돌리고 이 저장소의 MCP 서버만 붙여요.

  path metrics  (나) 지표 층 도구만      path sql  (가) 표 · SQL 도구만
  - 기본 도구(파일 · 셸 · 웹)는 다 끄고(--tools ""), 설정 · 훅 · 메모 파일을 안 읽고(--setting-sources ""), 우리 MCP만(--strict-mcp-config).
  - 마지막 답은 JSON 꼴(--json-schema)로 받아서 채점은 기계가 해요.

    python3 -B agent/ask.py metrics "2026년 6월 서초구 아파트 평당가 중앙값이 얼마예요?"
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
PY = REPO.parent / ".venv-agent/bin/python"
NEUTRAL = Path(tempfile.gettempdir()) / "realty-agent-run"   # 빈 폴더에서 돌려요 — 작업 폴더의 설정 · 메모 파일이 끼지 않게
DEFAULT_MODEL = "claude-sonnet-5-5"

PATH_LINE = {
    "metrics": "지표 층(시맨틱 레이어) 도구가 있어요. 먼저 `list_metrics`로 지표 정의(무엇을 세고 무엇을 빼는지)를 보고, "
               "`get_dimensions` · `get_dimension_values`로 나눌 칸과 값을 확인한 뒤 `query_metrics`로 물어요. "
               "질문에 맞는 지표가 정의에 없으면 다른 지표로 대신하지 말고 멈춰요. 기간은 `where`가 아니라 `start_time` · `end_time`으로 걸러요.",
    "sql": "PostgreSQL 표 도구가 있어요. 먼저 `get_tables`로 표와 칸을 보고, `execute_sql`로 SELECT 질의를 써서 답을 세요.",
}

SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["answer", "refuse", "clarify"]},
        "value": {"type": ["number", "null"]},
        "rows": {"type": ["array", "null"], "items": {"type": "array", "items": {"type": ["string", "number"]}, "minItems": 2, "maxItems": 2}},
        "unit": {"type": "string"},
        "note": {"type": "string"},
    },
    "required": ["status", "note"],
    "additionalProperties": False,
}


def ask(path: str, question: str, model: str = DEFAULT_MODEL, timeout: int = 600) -> dict:
    NEUTRAL.mkdir(parents=True, exist_ok=True)
    system = (HERE / "system_prompt.md").read_text(encoding="utf-8").replace("{PATH_LINE}", PATH_LINE[path])
    cfg = {"mcpServers": {"realty": {"command": str(PY), "args": [str(HERE / "mcp_server.py"), "--toolset", path]}}}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(cfg, f)
        cfg_path = f.name
    cmd = ["claude", "-p", question, "--model", model, "--system-prompt", system,
           "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--mcp-config", cfg_path,
           "--allowedTools", "mcp__realty__*", "--json-schema", json.dumps(SCHEMA, ensure_ascii=False),
           "--no-session-persistence", "--output-format", "json"]
    t0 = time.monotonic()
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=NEUTRAL, timeout=timeout)
    took = round(time.monotonic() - t0, 1)
    Path(cfg_path).unlink(missing_ok=True)
    try:
        d = json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"error": (p.stderr or p.stdout)[-1500:], "seconds": took}
    u = d.get("usage", {})
    return {
        "answer": d.get("structured_output"),
        "text": d.get("result"),
        "is_error": d.get("is_error"),
        "turns": d.get("num_turns"),
        "seconds": took,
        "tokens": {"input": u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0),
                   "output": u.get("output_tokens", 0)},
        "cost_usd_equiv": d.get("total_cost_usd"),
    }


if __name__ == "__main__":
    path, question = sys.argv[1], sys.argv[2]
    model = sys.argv[3] if len(sys.argv) > 3 else DEFAULT_MODEL
    print(json.dumps(ask(path, question, model), ensure_ascii=False, indent=1))
