"""행정동 붙이기 방법이 얼마나 맞나 — 원본 파일만으로 다시 셈해요(README 「정한 것과 그 이유」의 숫자를 내는 스크립트).

정답이 있는 거래 = 같은 지번(구 · 법정동 · 본번 · 부번)에 가게가 있어서 그 지번의 행정동을 아는 거래(① parcel).
그 거래들에 정답을 모르는 척하고 다른 방법을 해 봐요:
  ② 가장 가까운 지번 — 같은 법정동의 가게 지번 가운데 **자기 지번은 빼고** (|본번 차이|, |부번 차이|, 행정동 코드)가 가장 작은 지번의 행정동
  ③ 법정동 다수결 — 같은 법정동에서 가게가 가장 많은 행정동
해제 거래도 넣어요(행정동은 해제와 상관없이 붙여요). 아파트 · 연립다세대 둘 다.

    python3 -B check/matching_accuracy.py
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cross_check import RAW, parcels  # noqa: E402

JIBUN = re.compile(r"^(\d+)(?:-(\d+))?$")


def main():
    best, by_legal, legal = parcels()
    n = near_ok = near_none = legal_ok = 0
    for f in sorted((RAW / "rtms").glob("*/*/*.xml")):
        for it in ET.parse(f).getroot().iter("item"):
            v = {c.tag: (c.text or "").strip() for c in it}
            m = JIBUN.match(v.get("jibun") or "")
            if not m:
                continue
            g, umd, main_, sub = v["sggCd"], v["umdNm"], int(m.group(1)), int(m.group(2) or 0)
            truth = best.get((g, umd, main_, sub))
            if truth is None:
                continue
            n += 1
            cands = [c for c in by_legal.get((g, umd), []) if (c[0], c[1]) != (main_, sub)]
            if cands:
                near = min(cands, key=lambda c: (abs(c[0] - main_), abs(c[1] - sub), c[2]))[2]
                near_ok += near == truth
            else:
                near_none += 1
            legal_ok += legal.get((g, umd)) == truth
    print(f"정답이 있는 거래(같은 지번) {n:,}건")
    print(f"② 가장 가까운 지번: 맞음 {near_ok:,} · {100 * near_ok / n:.2f}% (자기 지번 말고 후보가 없음 {near_none:,}건 — 틀림으로 셈)")
    print(f"③ 법정동 다수결:   맞음 {legal_ok:,} · {100 * legal_ok / n:.2f}%")


if __name__ == "__main__":
    main()
