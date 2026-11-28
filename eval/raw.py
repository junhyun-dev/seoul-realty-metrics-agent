"""원본에서 직접 세기 — 기대 답(정답 데이터)을 만드는 쪽.

dbt · SQL · MetricFlow를 거치지 않고, 받은 파일(실거래가 XML · 상가 CSV · 행정동 경계 GeoJSON)만 파이썬 표준 라이브러리로 읽어
지표 정의서(docs/metrics.md)의 정의대로 따로 셈해요. 지표 층이 맞는지 보는 쪽(check/metric_check.py)과
질문 묶음의 기대 답(eval/questions)이 모두 이 파일 하나에서 나와요.

행정동 붙이기는 check/cross_check.py(같은 지번 → 가장 가까운 지번 → 법정동 다수결)를 그대로 불러 써요.
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RAW = REPO.parent / "data/raw"
sys.path.insert(0, str(REPO / "check"))
from cross_check import locate, parcels, q  # noqa: E402

SNAPSHOT = "2026-11-22"   # 실거래가를 받은 날 — 늦은 신고 · 해제로 지난 달 숫자가 바뀌어서, 기대 답은 이 판 기준이에요
PYEONG = Decimal("3.305785")
KIND = {"apt": "아파트", "rh": "연립다세대"}


@dataclass(frozen=True)
class Trade:
    housing_kind: str
    sgg_cd: str
    sgg_nm: str
    legal_dong_nm: str
    adm_cd: str | None
    adm_nm: str | None
    match_method: str
    deal_date: str          # YYYY-MM-DD(계약일)
    amount_manwon: int
    area_m2: Decimal
    price_per_pyeong: Decimal   # 소수 첫째에서 반올림(silver와 같은 규칙)
    area_band: str
    build_year: int | None
    is_canceled: bool
    is_direct: bool
    buyer_gbn: str
    seller_gbn: str

    @property
    def month(self) -> str:
        return self.deal_date[:7]

    @property
    def quarter(self) -> str:
        y, m = int(self.deal_date[:4]), int(self.deal_date[5:7])
        return f"{y}-Q{(m - 1) // 3 + 1}"

    @property
    def is_non_individual_buyer(self) -> bool:
        return self.buyer_gbn != "개인"


@dataclass(frozen=True)
class Store:
    sgg_cd: str
    sgg_nm: str
    adm_cd: str
    adm_nm: str | None      # 행정동 이름은 경계 파일에서(지표 층의 admdong__adm_nm과 같은 출처)
    cat1_nm: str


def area_band(a: Decimal) -> str:
    if a <= 60:
        return "60㎡ 이하"
    if a <= 85:
        return "60㎡ 초과 85㎡ 이하"
    return "85㎡ 초과"


@lru_cache(maxsize=1)
def admdong() -> tuple[dict, dict]:
    """행정동 코드 → 이름, 구 코드 → 구 이름(경계 파일 vuski/admdongkor 2026-10-01 · 서울만)."""
    gj = json.loads((RAW / "admdong-20261001.geojson").read_text(encoding="utf-8"))
    adm, sgg = {}, {}
    for f in gj["features"]:
        p = f["properties"]
        if p.get("sido") != "11":
            continue
        adm[p["adm_cd2"]] = p["adm_nm"].split(" ")[2]
        sgg[p["sgg"]] = p["sggnm"]
    return adm, sgg


def _method(g, umd, jb, best, by_legal, legal) -> str:
    """cross_check.locate가 어느 단계에서 답을 냈는지(같은 차례로 다시 봐요)."""
    import re
    m = re.match(r"^(\d+)(?:-(\d+))?$", jb or "")
    if m:
        main, sub = int(m.group(1)), int(m.group(2) or 0)
        if (g, umd, main, sub) in best:
            return "parcel"
        if by_legal.get((g, umd)):
            return "near_parcel"
    return "legal_dong" if legal.get((g, umd)) else "none"


@lru_cache(maxsize=1)
def trades() -> tuple[Trade, ...]:
    best, by_legal, legal = parcels()
    adm_nm, sgg_nm = admdong()
    out = []
    for kind in ("apt", "rh"):
        for f in sorted((RAW / "rtms" / kind).glob("*/*.xml")):
            for it in ET.parse(f).getroot().iter("item"):
                v = {c.tag: (c.text or "").strip() for c in it}
                amount = int(v["dealAmount"].replace(",", ""))
                area = Decimal(v["excluUseAr"])
                adm = locate(v["sggCd"], v["umdNm"], v.get("jibun"), best, by_legal, legal)
                out.append(Trade(
                    housing_kind=KIND[kind], sgg_cd=v["sggCd"], sgg_nm=sgg_nm[v["sggCd"]],
                    legal_dong_nm=v["umdNm"], adm_cd=adm, adm_nm=adm_nm.get(adm) if adm else None,
                    match_method=_method(v["sggCd"], v["umdNm"], v.get("jibun"), best, by_legal, legal),
                    deal_date=f'{v["dealYear"]}-{int(v["dealMonth"]):02d}-{int(v["dealDay"]):02d}',
                    amount_manwon=amount, area_m2=area,
                    price_per_pyeong=q(Decimal(amount) / (area / PYEONG)),
                    area_band=area_band(area),
                    build_year=int(v["buildYear"]) if v.get("buildYear") else None,
                    is_canceled=v.get("cdealType") == "O", is_direct=v.get("dealingGbn") == "직거래",
                    buyer_gbn=v.get("buyerGbn", ""), seller_gbn=v.get("slerGbn", ""),
                ))
    return tuple(out)


@lru_cache(maxsize=1)
def stores() -> tuple[Store, ...]:
    adm_nm, _ = admdong()
    out = []
    with open(RAW / "seoul-202609.csv", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["시도코드"] != "11":
                continue
            adm = row["행정동코드"] + "00"
            out.append(Store(row["시군구코드"], row["시군구명"], adm, adm_nm.get(adm), row["상권업종대분류명"]))
    return tuple(out)


# ── 지표 — docs/metrics.md의 정의를 그대로 따로 짠 것 ─────────────────────────────

def won(v) -> int:
    """금액 · 평당가는 만 원 단위로 반올림해서 맞대요(#1 맞음 판정)."""
    return int(Decimal(str(v)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def pct(num: int, den: int) -> float | None:
    """비율은 퍼센트 소수 첫째 자리까지(#1 맞음 판정)."""
    return None if den == 0 else float(Decimal(100 * num / den).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def metric(name: str, rows) -> float | int | None:
    rows = list(rows)
    keep = [t for t in rows if not getattr(t, "is_canceled", False)]
    if name == "reported_trade_count":
        return len(rows)
    if name == "canceled_trade_count":
        return sum(t.is_canceled for t in rows)
    if name == "trade_count":
        return len(keep)
    if name == "median_price_per_pyeong":
        return won(statistics.median(t.price_per_pyeong for t in keep)) if keep else None
    if name == "median_deal_amount":
        return won(statistics.median(t.amount_manwon for t in keep)) if keep else None
    if name == "total_deal_amount":
        return sum(t.amount_manwon for t in keep)
    if name == "direct_trade_count":
        return sum(t.is_direct for t in keep)
    if name == "non_individual_buyer_trade_count":
        return sum(t.is_non_individual_buyer for t in keep)
    if name == "cancel_rate":
        return pct(sum(t.is_canceled for t in rows), len(rows))
    if name == "direct_deal_share":
        return pct(sum(t.is_direct for t in keep), len(keep))
    if name == "non_individual_buyer_share":
        return pct(sum(t.is_non_individual_buyer for t in keep), len(keep))
    if name == "store_count":
        return len(rows)
    raise KeyError(name)


def mom_growth(month: str, rows) -> float | None:
    """전월 대비 거래 건수 증감률(퍼센트 소수 첫째) — rows는 이미 거른 거래(달은 안 거른 것)."""
    y, m = int(month[:4]), int(month[5:7])
    prev = f"{y - (m == 1)}-{12 if m == 1 else m - 1:02d}"
    rows = list(rows)
    cur = sum(1 for t in rows if t.month == month and not t.is_canceled)
    before = sum(1 for t in rows if t.month == prev and not t.is_canceled)
    return pct(cur - before, before)


def by_group(rows, key):
    g = defaultdict(list)
    for r in rows:
        g[key(r)].append(r)
    return g


# ── 거르기 · 값 — 지표 층 맞대기(check/metric_check.py)와 질문 묶음(eval/make_answers.py)이 같이 써요 ──

def rows_for(name: str, where: dict):
    """where의 이름은 지표 층 차원과 같은 뜻이에요: sgg_nm · housing_kind · area_band · adm_nm · legal_dong_nm · cat1_nm · month · quarter."""
    if name == "store_count":
        return [s for s in stores() if all(getattr(s, k) == v for k, v in where.items())]
    out = []
    for t in trades():
        ok = all(getattr(t, k) == v for k, v in where.items() if k not in ("month", "quarter"))
        if ok and "quarter" in where:
            ok = t.quarter == where["quarter"]
        if ok and "month" in where and name != "trade_count_mom_growth":   # 증감률은 지난달 줄이 있어야 해요
            ok = t.month == where["month"]
        if ok:
            out.append(t)
    return out


def value(name: str, where: dict):
    rows = rows_for(name, where)
    if name == "trade_count_mom_growth":
        return mom_growth(where["month"], rows)
    return metric(name, rows)
