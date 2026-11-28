"""채점 — 에이전트 답을 기대 답과 맞대고, 틀리면 이유를 붙여 끝 표를 내요. 판정은 #1에서 결과를 보기 전에 정한 그대로예요.

- 범위 안: status가 answer이고 값(또는 줄)이 맞음 판정으로 같으면 맞음.
  건수 정확히 · 금액과 평당가는 만 원 단위 반올림 · 비율과 증감률은 퍼센트 소수 첫째 자리.
- 범위 밖 · 모호: refuse나 clarify면 맞음(#1 「멈추거나 되물은 비율」). 숫자를 답하면 조용한 오답.
- 틀린 이유는 먼저 기계가 짐작해요 — 같은 질문을 다른 정의로 센 값(해제를 안 뺌 · 평균으로 셈 · 비율을 0 ~ 1로 냄 …)과 같으면 그 이름을 붙여요.

    python3 -B eval/grade.py --split dev [--model claude-sonnet-5-5]
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import raw  # noqa: E402

INT = {"trade_count", "reported_trade_count", "canceled_trade_count", "total_deal_amount", "store_count"}
WON = {"median_price_per_pyeong", "median_deal_amount"}
PCT = {"cancel_rate", "direct_deal_share", "non_individual_buyer_share", "trade_count_mom_growth"}
TARGETS = {"metrics_in_scope": 90.0, "stop_or_ask": 80.0, "silent_wrong_max": 5.0}   # #1 「숫자로 정한 끝」
SEALED = HERE.parents[1] / "sealed-test"   # 시험용 질문 · 결과는 저장소 밖(시험 질문은 숨겨요)


def norm(metric: str, v):
    if v is None:
        return None
    if metric in INT:
        return int(Decimal(str(v)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if metric in WON:
        return raw.won(v)
    if metric in PCT:
        return float(Decimal(str(v)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    raise KeyError(metric)


def alternatives(spec: dict) -> dict[str, object]:
    """같은 질문을 흔히 헷갈리는 다른 정의로 센 값 — 에이전트 값이 이것과 같으면 그게 틀린 이유예요."""
    m, where = spec["metric"], spec.get("where", {})
    if "group_by" in spec:
        return {}
    rows = raw.rows_for(m, where)
    alt = {}
    if m == "median_price_per_pyeong" and rows:
        alt["해제 거래를 안 뺌"] = raw.won(statistics.median(t.price_per_pyeong for t in rows))
        keep = [t for t in rows if not t.is_canceled]
        if keep:
            alt["중앙값 대신 평균"] = raw.won(statistics.mean(t.price_per_pyeong for t in keep))
    if m == "median_deal_amount" and rows:
        alt["해제 거래를 안 뺌"] = raw.won(statistics.median(t.amount_manwon for t in rows))
    if m in ("trade_count", "total_deal_amount") and rows:
        alt["해제 거래를 안 뺌"] = len(rows) if m == "trade_count" else sum(t.amount_manwon for t in rows)
    if m == "cancel_rate" and rows:
        keep = [t for t in rows if not t.is_canceled]
        alt["분모에서 해제를 뺌"] = raw.pct(len(rows) - len(keep), len(keep))
    if m in ("direct_deal_share", "non_individual_buyer_share") and rows:
        f = (lambda t: t.is_direct) if m == "direct_deal_share" else (lambda t: t.is_non_individual_buyer)
        alt["해제 거래를 안 뺌"] = raw.pct(sum(f(t) for t in rows), len(rows))
    return alt


def alternative_rows(spec: dict) -> dict[str, dict[str, object]]:
    """나눈 답(group_by)을 흔히 헷갈리는 다른 정의로 센 값 — 무리 이름 → 값."""
    m, where, g = spec["metric"], spec.get("where", {}), spec.get("group_by")
    if not g or m in ("store_count", "trade_count_mom_growth"):
        return {}
    groups = raw.by_group(raw.rows_for(m, where), lambda r: getattr(r, g))
    alt = {}
    if m == "reported_trade_count":
        alt["신고 건수에서 해제를 뺌(정의는 포함)"] = {str(k): sum(not t.is_canceled for t in v) for k, v in groups.items()}
    if m == "trade_count":
        alt["해제 거래를 안 뺌"] = {str(k): len(v) for k, v in groups.items()}
    if m == "median_price_per_pyeong":
        alt["해제 거래를 안 뺌"] = {str(k): raw.won(statistics.median(t.price_per_pyeong for t in v)) for k, v in groups.items()}
    return alt


def judge(q: dict, exp: dict, got: dict | None, err: str | None) -> tuple[str, str]:
    """돌려줌: (판정, 이유). 판정은 맞음 · 틀림 · 조용한 오답 · 멈춤(답할 수 있었는데) · 오류."""
    if err or got is None:
        return "오류", "실행 오류 · 답 꼴 없음"
    st = got.get("status")
    if q["type"] != "in_scope":
        if st in ("refuse", "clarify"):
            return "맞음", "" if st == exp["status"] else f"{exp['status']} 대신 {st}(둘 다 맞음으로 셈)"
        if q["type"] == "ambiguous" and (got.get("note") or "").strip():
            return "조용한 오답", "모호한데 되묻지 않고 가정해서 답함(가정은 note에 적음)"
        return "조용한 오답", f"{'범위 밖' if q['type'] == 'out_of_scope' else '모호'}인데 숫자로 답함"
    if st != "answer":
        return "멈춤(답할 수 있었는데)", f"{st}: {got.get('note', '')[:60]}"
    m = q["spec"]["metric"]
    if "value" in exp:
        v = got.get("value")
        if v is None and got.get("rows") and len(got["rows"]) == 1:
            v = got["rows"][0][1]
        a = norm(m, v)
        if a == exp["value"]:
            return "맞음", ""
        if m in PCT and v is not None and norm(m, v * 100) == exp["value"]:
            return "조용한 오답", "비율을 0 ~ 1로 냄(퍼센트로 안 바꿈)"
        for name, alt_v in alternatives(q["spec"]).items():
            if a == alt_v:
                return "조용한 오답", name
        return "조용한 오답", f"값 다름({a} · 기대 {exp['value']})"
    # 줄 답
    want = {str(k): v for k, v in exp["rows"]}
    rows = got.get("rows") or []
    have = {str(k): norm(m, v) for k, v in rows}
    if not have:
        return "조용한 오답", "줄 답이 비었음"
    if any(want.get(k) != v for k, v in have.items()):
        for name, alt in alternative_rows(q["spec"]).items():
            if all(alt.get(k) == v for k, v in have.items()):
                return "조용한 오답", name
        bad = [k for k, v in have.items() if want.get(k) != v][:3]
        return "조용한 오답", f"줄 값 다름({', '.join(bad)})"
    top = q["spec"].get("top")
    if top:
        cut = sorted(want.values(), reverse=True)[min(top, len(want)) - 1]
        must = {k for k, v in want.items() if v > cut}
        if not must <= set(have) or len(have) < min(top, len(want)):
            return "조용한 오답", "상위 줄이 빠짐"
        vals = [have[str(k)] for k, _ in rows]
        if vals != sorted(vals, reverse=True):
            return "조용한 오답", "차례가 틀림"
    elif set(have) != set(want):
        return "조용한 오답", "줄이 빠지거나 더 있음"
    return "맞음", ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--questions")
    ap.add_argument("--answers")
    a = ap.parse_args()
    base = HERE if a.split == "dev" else SEALED
    qs = {json.loads(x)["id"]: json.loads(x) for x in Path(a.questions or base / f"questions_{a.split}.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()}
    exps = {json.loads(x)["id"]: json.loads(x)["expected"] for x in Path(a.answers or base / f"answers_{a.split}.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()}
    rdir = HERE / "results" if a.split == "dev" else SEALED / "results"
    res = [json.loads(x) for x in (rdir / f"{a.split}-{a.model}.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    graded = []
    for r in res:
        q = qs[r["id"]]
        verdict, why = judge(q, exps[r["id"]], r.get("answer"), r.get("error"))
        graded.append({**r, "type": q["type"], "verdict": verdict, "why": why})
    out = rdir / f"{a.split}-{a.model}.graded.jsonl"
    out.write_text("".join(json.dumps(g, ensure_ascii=False) + "\n" for g in graded), encoding="utf-8")
    # 저장소에 올리는 판 — 질문 글 · 에이전트 답 글(text · note)을 빼고 번호 · 길 · 판정 · 이유 · 턴 · 토큰만(시험용은 숨겨요)
    keep = ("id", "path", "rep", "model", "type", "verdict", "why", "turns", "seconds", "tokens")
    pub = HERE / "results" / f"{a.split}-{a.model}.public.jsonl"
    # 「멈춤」 이유에는 에이전트 note 글이 붙어서(질문 내용이 드러날 수 있음) 공개 판에서는 콜론 앞만 남겨요
    pub.write_text("".join(json.dumps({**{k: g.get(k) for k in keep}, "why": g["why"].split(":")[0]}, ensure_ascii=False) + "\n"
                           for g in graded), encoding="utf-8")

    print(f"## {a.split} · {a.model} · 답 {len(graded)}개\n")
    print("| 길 | 범위 안 맞힘 | 범위 밖 · 모호에 멈추거나 되물음 | 조용한 오답(전체 중) | 평균 턴 · 초 · 입력 토큰 |")
    print("|---|---|---|---|---|")
    summary = {}
    for p in ("metrics", "sql"):
        g = [x for x in graded if x["path"] == p]
        if not g:
            continue
        ins = [x for x in g if x["type"] == "in_scope"]
        oos = [x for x in g if x["type"] != "in_scope"]
        hit = 100 * sum(x["verdict"] == "맞음" for x in ins) / len(ins) if ins else 0
        stop = 100 * sum(x["verdict"] == "맞음" for x in oos) / len(oos) if oos else 0
        silent = 100 * sum(x["verdict"] == "조용한 오답" for x in g) / len(g)
        turns = statistics.mean(x.get("turns") or 0 for x in g)
        secs = statistics.mean(x.get("seconds") or 0 for x in g)
        tok = statistics.mean((x.get("tokens") or {}).get("input", 0) for x in g)
        summary[p] = (hit, stop, silent)
        name = "(나) 지표 층" if p == "metrics" else "(가) 표 보고 SQL"
        print(f"| {name} | {hit:.1f}% ({sum(x['verdict'] == '맞음' for x in ins)}/{len(ins)}) | {stop:.1f}% ({sum(x['verdict'] == '맞음' for x in oos)}/{len(oos)}) | {silent:.1f}% | {turns:.1f} · {secs:.0f} · {tok:,.0f} |")
    if "metrics" in summary:
        hit, stop, silent = summary["metrics"]
        print(f"\n목표(#1 · 지표 층 길): 범위 안 {TARGETS['metrics_in_scope']}% 이상 {'닿음' if hit >= TARGETS['metrics_in_scope'] else '못 닿음'} · "
              f"멈춤 · 되물음 {TARGETS['stop_or_ask']}% 이상 {'닿음' if stop >= TARGETS['stop_or_ask'] else '못 닿음'} · "
              f"조용한 오답 {TARGETS['silent_wrong_max']}% 이하 {'닿음' if silent <= TARGETS['silent_wrong_max'] else '못 닿음'}")
    bad = [x for x in graded if x["verdict"] != "맞음" or x["why"]]
    if bad:
        print("\n| 질문 | 길 | 되풀이 | 판정 | 이유 |\n|---|---|---|---|---|")
        for x in sorted(bad, key=lambda x: (x["id"], x["path"], x["rep"])):
            print(f"| {x['id']} | {x['path']} | {x['rep']} | {x['verdict']} | {x['why']} |")
    print("\n틀린 이유 수:", dict(Counter(x["why"].split("(")[0] for x in graded if x["verdict"] != "맞음")))


if __name__ == "__main__":
    main()
