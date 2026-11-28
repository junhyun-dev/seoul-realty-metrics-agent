"""원본에서 따로 셈해 맞대기 — 끝 조건 「행정동 셋의 평당가를 원본에서 따로 셈한 값과 맞대요」.

SQL · dbt를 거치지 않고 받은 파일(실거래가 XML · 상가 CSV)만 파이썬 표준 라이브러리로 읽어
같은 규칙(같은 지번 → 가장 가까운 지번 → 법정동에서 가장 많은 행정동 · 해제 제외 · 평당가 소수 첫째에서 반올림 → 중앙값)을
따로 짜서 셈하고, gold.gld_admdong_price의 값과 비교해요. 다르면 끝 코드 1.
    python3 -B check/cross_check.py 1165057000 1162062500 1150054000
"""
import csv
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw"
JIBUN = re.compile(r"^(\d+)(?:-(\d+))?$")


def q(v, places="0.1"):
    return Decimal(v).quantize(Decimal(places), rounding=ROUND_HALF_UP)


def parcels():
    cnt = defaultdict(Counter)            # (구, 법정동, 본번, 부번) → 행정동별 가게 수
    legal = defaultdict(Counter)          # (구, 법정동) → 행정동별 가게 수
    with open(RAW / "seoul-202609.csv", encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        for row in r:
            if row["시도코드"] != "11":
                continue
            adm = row["행정동코드"] + "00"
            legal[(row["시군구코드"], row["법정동명"])][adm] += 1
            if row["지번본번지"]:
                cnt[(row["시군구코드"], row["법정동명"], int(row["지번본번지"]), int(row["지번부번지"] or 0))][adm] += 1
    pick = lambda c: sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
    best = {k: pick(c) for k, c in cnt.items()}
    by_legal = defaultdict(list)
    for (g, l, m, s), adm in best.items():
        by_legal[(g, l)].append((m, s, adm))
    return best, by_legal, {k: pick(c) for k, c in legal.items()}


def locate(g, umd, jb, best, by_legal, legal):
    m = JIBUN.match(jb or "")
    if m:
        main, sub = int(m.group(1)), int(m.group(2) or 0)
        if (g, umd, main, sub) in best:
            return best[(g, umd, main, sub)]
        cands = by_legal.get((g, umd))
        if cands:
            return min(cands, key=lambda c: (abs(c[0] - main), abs(c[1] - sub), c[2]))[2]
    return legal.get((g, umd))


def main():
    targets = sys.argv[1:]
    best, by_legal, legal = parcels()
    ppp = defaultdict(list)
    for f in sorted((RAW / "rtms/apt").glob("*/*.xml")):
        for it in ET.parse(f).getroot().iter("item"):
            v = {c.tag: (c.text or "").strip() for c in it}
            if v.get("cdealType") == "O":
                continue
            adm = locate(v["sggCd"], v["umdNm"], v.get("jibun"), best, by_legal, legal)
            if adm in targets:
                amount = Decimal(v["dealAmount"].replace(",", ""))
                area = Decimal(v["excluUseAr"])
                ppp[adm].append(q(amount / (area / Decimal("3.305785"))))
    pw = (Path.home() / ".secrets/realty_pg_password").read_text().strip()
    sql = ("select adm_cd || '|' || adm_nm || '|' || apt_n || '|' || coalesce(apt_median_ppp::text, '') "
           "from gold.gld_admdong_price where adm_cd in (" + ",".join(f"'{t}'" for t in targets) + ")")
    out = subprocess.run(["docker", "exec", "-e", f"PGPASSWORD={pw}", "realty-pg", "psql", "-U", "postgres", "-d", "realty",
                          "-tAc", sql], capture_output=True, text=True, check=True).stdout.split()
    bad = 0
    print("행정동\t원본에서 셈(건 · 중앙값)\tgold(건 · 중앙값)\t같나")
    for line in sorted(out):
        adm, nm, n, med = line.split("|")
        mine_n, mine_med = len(ppp[adm]), q(median(ppp[adm]), "1") if ppp[adm] else None
        same = mine_n == int(n) and str(mine_med) == med
        bad += not same
        print(f"{nm}({adm})\t{mine_n} · {mine_med}\t{n} · {med}\t{'같음' if same else '다름'}")
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
