"""지표 층 맞대기 — 지표마다 MetricFlow(`mf query`)가 낸 값과 원본에서 직접 센 값(eval/raw.py)이 같은가.

#2의 닫는 조건 2번이에요. 같음은 #1에서 결과를 보기 전에 정한 판정으로 봐요:
건수는 정확히 · 금액과 평당가는 만 원 단위 반올림 · 비율은 퍼센트 소수 첫째 자리.
칸마다 거르는 조건(구 · 유형 · 달 …)을 바꿔 가며, 지표 하나에 칸 하나 이상을 둬요. 다르면 끝 코드 1.

    python3 -B check/metric_check.py
"""
from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "eval"))
import raw  # noqa: E402

# (지표 묶음, 거르는 조건) — 거르는 조건 이름은 지표 층의 차원과 원본 쪽 칸을 같이 가리켜요
PROBES = [
    (["trade_count", "reported_trade_count", "canceled_trade_count", "cancel_rate", "median_price_per_pyeong"],
     {"sgg_nm": "서초구", "housing_kind": "아파트", "month": "2026-06"}),
    (["trade_count", "median_deal_amount"], {"sgg_nm": "송파구", "housing_kind": "아파트", "month": "2026-05"}),
    (["trade_count", "direct_deal_share"], {"sgg_nm": "마포구", "housing_kind": "연립다세대", "month": "2026-03"}),
    (["total_deal_amount", "trade_count"], {"housing_kind": "아파트", "month": "2025-12"}),
    (["direct_deal_share", "trade_count"], {"housing_kind": "연립다세대", "quarter": "2026-Q3"}),
    (["median_price_per_pyeong"], {"sgg_nm": "강남구", "housing_kind": "아파트", "area_band": "85㎡ 초과", "quarter": "2026-Q1"}),
    (["non_individual_buyer_share", "cancel_rate"], {"housing_kind": "아파트"}),
    (["median_price_per_pyeong", "trade_count"], {"adm_nm": "반포1동", "housing_kind": "아파트"}),
    (["store_count"], {"sgg_nm": "서초구", "cat1_nm": "음식"}),
    (["store_count"], {}),
    (["trade_count_mom_growth"], {"housing_kind": "아파트", "month": "2026-09"}),
]

DIM = {   # 거르는 조건 → 지표 층 차원
    "sgg_nm": "sgg__sgg_nm", "housing_kind": "trade__housing_kind", "area_band": "trade__area_band",
    "adm_nm": "admdong__adm_nm", "cat1_nm": "store__cat1_nm",
}
INT_METRICS = {"trade_count", "reported_trade_count", "canceled_trade_count", "total_deal_amount", "store_count",
               "direct_trade_count", "non_individual_buyer_trade_count"}
WON_METRICS = {"median_price_per_pyeong", "median_deal_amount"}
PCT_METRICS = {"cancel_rate", "direct_deal_share", "non_individual_buyer_share", "trade_count_mom_growth"}


def time_range(cond):
    """달 · 분기는 where가 아니라 --start-time · --end-time으로 걸러요.
    where에 시간을 넣으면 지난달과 맞대는 지표(offset)의 지난달 줄까지 걸러져 빈 값이 나와요(11/28 이 검사에서 찾음)."""
    if "month" in cond:
        y, m = map(int, cond["month"].split("-"))
        return "metric_time__month", f"{y}-{m:02d}-01", f"{y + (m == 12)}-{1 if m == 12 else m + 1:02d}-01"
    if "quarter" in cond:
        y, qn = cond["quarter"].split("-Q")
        y, s = int(y), (int(qn) - 1) * 3 + 1
        return "metric_time__quarter", f"{y}-{s:02d}-01", f"{y + (s == 10)}-{1 if s == 10 else s + 3:02d}-01"
    return None


def mf_value(metrics, cond):
    group, where = [], []
    for k, v in cond.items():
        if k in DIM:
            group.append(DIM[k])
            where.append(f"{{{{ Dimension('{DIM[k]}') }}}} = '{v}'")
    tr = time_range(cond)
    with tempfile.NamedTemporaryFile(suffix=".csv") as out:
        cmd = [str(REPO / "bin/mf.sh"), "query", "--quiet", "--metrics", ",".join(metrics), "--csv", out.name]
        if tr:
            group.append(tr[0])
            # 끝은 그 기간의 마지막 날 — 다음 기간 첫날을 주면 달 · 분기 단위에서 그 기간이 통째로 끼어요
            last = date.fromisoformat(tr[2]) - timedelta(days=1)
            cmd += ["--start-time", tr[1], "--end-time", last.isoformat()]
        if group:
            cmd += ["--group-by", ",".join(group)]
        if where:
            cmd += ["--where", " and ".join(where)]
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        rows = list(csv.DictReader(open(out.name, encoding="utf-8")))
    assert len(rows) == 1, (metrics, cond, rows)
    return rows[0]


def normalise(metric, v):
    if v in ("", None):
        return None
    if metric in INT_METRICS:
        return int(float(v))
    if metric in WON_METRICS:
        return raw.won(v)
    if metric in PCT_METRICS:
        return float(raw.Decimal(100 * float(v)).quantize(raw.Decimal("0.1"), rounding=raw.ROUND_HALF_UP))
    raise KeyError(metric)


def main():
    bad = n = 0
    print(f"기대 답 기준: 실거래가 {raw.SNAPSHOT}에 받은 판 · 상가 2026-09-30 판\n")
    print("지표\t거르는 조건\t지표 층(mf)\t원본 직접 셈\t같나")
    for metrics, cond in PROBES:
        got = mf_value(metrics, cond)
        label = " · ".join(f"{v}" for v in cond.values()) or "서울 전체"
        for m in metrics:
            a, b = normalise(m, got[m]), raw.value(m, cond)
            same = a == b
            n += 1
            bad += not same
            print(f"{m}\t{label}\t{a}\t{b}\t{'같음' if same else '다름'}")
    print(f"\n칸 {n}개 · 같음 {n - bad} · 다름 {bad}")
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
