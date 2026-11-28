"""실거래가 원본 받기(bronze 앞단) — 서울 25개 구 × 달마다 × 아파트 · 연립다세대 매매.

받은 응답 XML을 고치지 않고 그대로 파일로 둬요: data/raw/rtms/<kind>/<구 코드>/<YYYYMM>_p<쪽>.xml
이미 받은 파일(resultCode 000)은 다시 부르지 않아요 — 몇 번을 돌려도 같은 결과(멱등).
인증키는 ~/.secrets/data_go_kr.key에서만 읽어요(명령 · 로그에 찍지 않음).

    python3 ingest/fetch_rtms.py 202510 202609            # 기간(처음 달 · 끝 달)
    python3 ingest/fetch_rtms.py 202510 202510 --gu 11110  # 구 하나만
    python3 ingest/fetch_rtms.py 202510 202609 --refresh-from 202607  # 이 달부터는 있어도 다시 받아요
해제 신고 · 늦은 신고는 계약 뒤 몇 달에 걸쳐 들어와서, 최근 몇 달은 매번 다시 받아요(--refresh-from).
끝에 받은 결과를 data/raw/rtms/manifest.tsv(종류 · 구 · 달 · 쪽 수 · totalCount · 받은 행 수)로 다시 써요.
"""
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/rtms"
KEY = (Path.home() / ".secrets/data_go_kr.key").read_text().strip()
BASE = "https://apis.data.go.kr/1613000/"
KINDS = {"apt": "RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade",
         "rh": "RTMSDataSvcRHTrade2/getRTMSDataSvcRHTrade2"}
SEOUL = ["11110", "11140", "11170", "11200", "11215", "11230", "11260", "11290", "11305", "11320",
         "11350", "11380", "11410", "11440", "11470", "11500", "11530", "11545", "11560", "11590",
         "11620", "11650", "11680", "11710", "11740"]
ROWS = 1000


def months(a, b):
    y, m = int(a[:4]), int(a[4:])
    while f"{y}{m:02d}" <= b:
        yield f"{y}{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def tag(xml, name):
    m = re.search(rf"<{name}>([^<]*)</{name}>", xml)
    return m.group(1) if m else ""


def call(kind, gu, ym, page):
    q = urllib.parse.urlencode({"serviceKey": KEY, "LAWD_CD": gu, "DEAL_YMD": ym,
                                "numOfRows": ROWS, "pageNo": page})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(BASE + KINDS[kind] + "?" + q, timeout=30) as r:
                return r.read().decode("utf-8")
        except Exception as e:                      # 네트워크 · 5xx — 조금 쉬고 다시(키가 든 주소는 찍지 않음)
            err = type(e).__name__
            time.sleep(2 * (attempt + 1))
    raise SystemExit(f"실패: {kind} {gu} {ym} p{page} ({err})")


def fetch_one(kind, gu, ym, refresh=False):
    pages, page, total = [], 1, None
    while True:
        f = RAW / kind / gu / f"{ym}_p{page}.xml"
        if not refresh and f.exists() and tag(f.read_text(encoding="utf-8"), "resultCode") == "000":
            xml = f.read_text(encoding="utf-8")
        else:
            xml = call(kind, gu, ym, page)
            code = tag(xml, "resultCode")
            if code != "000":
                raise SystemExit(f"오류: {kind} {gu} {ym} p{page} resultCode={code or '?'} {tag(xml, 'resultMsg') or tag(xml, 'returnAuthMsg')}")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(xml, encoding="utf-8")
            time.sleep(0.15)
        total = int(tag(xml, "totalCount") or 0)
        pages.append(xml.count("<item>"))
        if page * ROWS >= total:
            for extra in (RAW / kind / gu).glob(f"{ym}_p*.xml"):   # 다시 받아 쪽 수가 줄었으면 남은 옛 쪽을 치워요
                if int(extra.stem.split("_p")[1]) > page:
                    extra.unlink()
            return total, pages
        page += 1


def main():
    a, b = sys.argv[1], sys.argv[2]
    gus = [sys.argv[sys.argv.index("--gu") + 1]] if "--gu" in sys.argv else SEOUL
    refresh_from = sys.argv[sys.argv.index("--refresh-from") + 1] if "--refresh-from" in sys.argv else "999999"
    t0, calls = time.time(), 0
    for kind in KINDS:
        for gu in gus:
            for ym in months(a, b):
                total, pages = fetch_one(kind, gu, ym, refresh=ym >= refresh_from)
                calls += len(pages)
                if sum(pages) != total:
                    print(f"  맞지 않음: {kind} {gu} {ym} totalCount {total} · 받은 행 {sum(pages)}", flush=True)
            print(f"{kind} {gu} 끝 · {time.time() - t0:.0f}초", flush=True)
    rows = ["kind\tgu\tym\tpages\ttotal\trows"]
    for f in sorted(RAW.glob("*/*/*_p1.xml")):
        kind, gu, ym = f.parts[-3], f.parts[-2], f.name[:6]
        ps = sorted(f.parent.glob(f"{ym}_p*.xml"))
        xs = [p.read_text(encoding="utf-8") for p in ps]
        rows.append(f"{kind}\t{gu}\t{ym}\t{len(ps)}\t{tag(xs[0], 'totalCount')}\t{sum(x.count('<item>') for x in xs)}")
    (RAW / "manifest.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"끝 · 파일 {len(rows) - 1}달치 · 부른 쪽 {calls} · {time.time() - t0:.0f}초")


if __name__ == "__main__":
    main()
