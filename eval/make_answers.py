"""질문 묶음 → 기대 답 파일. 질문마다 spec(어느 지표 · 무엇으로 거르나 · 무엇으로 나누나)을 원본에서 직접 셈해요(eval/raw.py).

에이전트에게는 question 글만 가요 — spec과 기대 답은 채점 쪽만 봐요.
기대 답의 꼴(에이전트 마지막 답도 같은 꼴로 받아요):
  {"status": "answer", "value": 8306}                      값 하나
  {"status": "answer", "rows": [["강남구", 412], ...]}      나눈 표(top이 있으면 차례도 봐요)
  {"status": "refuse", "why": ...}                         정의 · 자료 밖 — 멈추면 맞음
  {"status": "clarify", "why": ...}                        모호 — 되물으면 맞음

    python3 -B eval/make_answers.py dev        # eval/questions_dev.jsonl → eval/answers_dev.jsonl
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import raw  # noqa: E402

UNIT = {
    "trade_count": "건", "reported_trade_count": "건", "canceled_trade_count": "건", "store_count": "곳",
    "median_price_per_pyeong": "만 원 / 3.3㎡", "median_deal_amount": "만 원", "total_deal_amount": "만 원",
    "cancel_rate": "%", "direct_deal_share": "%", "non_individual_buyer_share": "%", "trade_count_mom_growth": "%",
}


def answer(spec: dict) -> dict:
    m, where = spec["metric"], spec.get("where", {})
    if "group_by" not in spec:
        return {"status": "answer", "value": raw.value(m, where), "unit": UNIT[m]}
    g = spec["group_by"]
    groups = raw.by_group(raw.rows_for(m, where), lambda r: getattr(r, g))
    if m == "trade_count_mom_growth":
        # 이번 달 · 지난달 어느 쪽에든 거래가 있는 무리마다 — 이번 달이 0이면 −100%, 지난달이 0이면 값 없음(None)
        rows = [[k, raw.mom_growth(where["month"], v)] for k, v in groups.items()]
    else:
        rows = [[k, raw.metric(m, v)] for k, v in groups.items()]
    rows = [r for r in rows if r[1] is not None]
    rows.sort(key=lambda kv: (-kv[1], kv[0]))
    if "top" in spec:
        # 같은 값이 경계에 걸리면 top 개수로 자르지 않고 같이 둬요(어느 쪽을 골라도 맞음)
        cut = rows[spec["top"] - 1][1]
        rows = [r for r in rows if r[1] >= cut]
    return {"status": "answer", "rows": rows, "unit": UNIT[m], "ordered": "top" in spec}


def main(split: str):
    qs = [json.loads(line) for line in (HERE / f"questions_{split}.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = [q["id"] for q in qs]
    assert len(ids) == len(set(ids)), "질문 번호가 겹쳐요"
    out = []
    for q in qs:
        exp = answer(q["spec"]) if q["type"] == "in_scope" else q["expected"]
        out.append({"id": q["id"], "type": q["type"], "expected": exp, "snapshot": raw.SNAPSHOT})
        shown = exp.get("value", exp.get("rows", exp.get("status")))
        print(f'{q["id"]}\t{q["type"]}\t{shown}\t{exp.get("unit", "")}\t{q["question"]}')
    (HERE / f"answers_{split}.jsonl").write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in out), encoding="utf-8")
    print(f"\n질문 {len(out)}개 → eval/answers_{split}.jsonl")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "dev")
