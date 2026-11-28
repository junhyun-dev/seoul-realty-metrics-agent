"""행정동 지도 한 장 — gold.gld_admdong_price를 읽어 SVG로 그리고 PNG로 떠요.

색 = 아파트 매매 평당가 중앙값(만 원 / 전용 3.3㎡ · 해제 제외) · 거래 5건 미만은 빗금.
숫자 = 가게 수(점이 다각형 안에 드는 것 · 공간 조인) — 백 곳 단위로 반올림.
도형은 PostGIS가 EPSG:5179(미터)로 바꾸고 12m 안쪽 꺾임을 줄여(그림에서 1px ≈ 30m) SVG 경로로 내줘요(ST_AsSVG).
    python map/render_map.py [--pick 1162058500]   # 파랑 굵은 테두리 = 고른 동(맞대 본 동)
"""
import glob
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import psycopg2

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out"
W, PAD, TOP, SIDE = 1400, 30, 92, 300
BREAKS = [3000, 4000, 5000, 7000]
COLORS = ["#eef4fd", "#c7dcf8", "#8fb8ef", "#4a86dc", "#1e5bb8"]   # 파랑 하나의 진하기
FONT = "'Noto Sans KR','Malgun Gothic','Apple SD Gothic Neo',sans-serif"


def conn():
    pw = (Path.home() / ".secrets/realty_pg_password").read_text().strip()
    return psycopg2.connect(host="127.0.0.1", port=5434, dbname="realty", user="postgres", password=pw)


def klass(v):
    if v is None:
        return None
    for i, b in enumerate(BREAKS):
        if v < b:
            return i
    return len(BREAKS)


def main():
    picks = sys.argv[sys.argv.index("--pick") + 1].split(",") if "--pick" in sys.argv else []
    with conn() as c, c.cursor() as cur:
        cur.execute("""select st_xmin(e), st_ymin(e), st_xmax(e), st_ymax(e)
                       from (select st_extent(st_transform(geom, 5179)) e from gold.gld_admdong_price) x""")
        x0, y0, x1, y1 = cur.fetchone()
        cur.execute("""select adm_cd, adm_nm, sgg_nm, apt_n, apt_median_ppp, stores_by_space,
                              st_assvg(st_simplifypreservetopology(st_transform(geom, 5179), 12), 0, 0),
                              st_x(st_transform(st_pointonsurface(geom), 5179)),
                              st_y(st_transform(st_pointonsurface(geom), 5179))
                       from gold.gld_admdong_price""")
        dongs = cur.fetchall()
        cur.execute("""select sgg_nm, st_assvg(st_simplifypreservetopology(st_transform(st_union(geom), 5179), 12), 0, 0),
                              st_x(st_transform(st_pointonsurface(st_union(geom)), 5179)),
                              st_y(st_transform(st_pointonsurface(st_union(geom)), 5179))
                       from gold.gld_admdong_price group by sgg_nm""")
        gus = cur.fetchall()
        cur.execute("""select count(*) filter (where not is_canceled), min(deal_date), max(deal_date)
                       from silver.slv_trade_located where kind = 'apt' and adm_cd is not null""")
        apt_total, d0, d1 = cur.fetchone()
    mw = W - SIDE - 2 * PAD
    s = mw / (x1 - x0)
    mh = (y1 - y0) * s
    H = int(TOP + mh + 70)
    # ST_AsSVG는 y를 뒤집어 내줘요(-y) → 화면 좌표 = (x - x0) * s, (-y + y1) * s
    tf = f'transform="translate({PAD:.1f},{TOP:.1f}) scale({s:.6f}) translate({-x0:.1f},{y1:.1f})"'
    sw = 1 / s
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">',
         f'<rect width="{W}" height="{H}" fill="#fff"/>',
         '<defs><pattern id="few" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
         '<line x1="0" y1="0" x2="0" y2="6" stroke="#b8bcc4" stroke-width="1.2"/></pattern></defs>',
         f'<text x="{PAD}" y="38" font-size="24" font-weight="700" fill="#1b1f24">서울 행정동 427곳 — 아파트 평당가와 가게 수</text>',
         f'<text x="{PAD}" y="64" font-size="14" fill="#555">색 = 아파트 매매 평당가 중앙값(만 원 / 전용 3.3㎡ · 계약 {d0:%Y-%m} ~ {d1:%Y-%m} · 해제 제외 · {apt_total:,}건) · '
         f'숫자 = 가게 수(백 곳)</text>',
         f'<g {tf}>']
    for adm_cd, nm, gu, n, ppp, stores, path, cx, cy in dongs:
        k = klass(ppp) if n >= 5 else None
        fill = "url(#few)" if k is None else COLORS[k]
        o.append(f'<path d="{path}" fill="{fill}" stroke="#ffffff" stroke-width="{sw * 0.8:.2f}"><title>{gu} {nm} · 아파트 {n}건 · '
                 f'{"" if ppp is None else f"{int(ppp):,}만 원/3.3㎡ · "}가게 {stores:,}</title></path>')
    for gu, path, cx, cy in gus:
        o.append(f'<path d="{path}" fill="none" stroke="#3a3f47" stroke-width="{sw * 1.4:.2f}"/>')
    for adm_cd, nm, gu, n, ppp, stores, path, cx, cy in dongs:
        if adm_cd in picks:                          # 흰 테 위에 파랑 — 진한 칸에서도 보이게
            o.append(f'<path d="{path}" fill="none" stroke="#ffffff" stroke-width="{sw * 7:.2f}"/>')
            o.append(f'<path d="{path}" fill="none" stroke="#1e5bb8" stroke-width="{sw * 3.5:.2f}"/>')
    o.append('</g>')
    for adm_cd, nm, gu, n, ppp, stores, path, cx, cy in dongs:
        px, py = PAD + (cx - x0) * s, TOP + (y1 - cy) * s
        k = klass(ppp) if n >= 5 else None
        col = "#ffffff" if k is not None and k >= 3 else "#2b2f36"
        o.append(f'<text x="{px:.1f}" y="{py + 3:.1f}" font-size="8.5" text-anchor="middle" fill="{col}">{round(stores / 100):d}</text>')
    for gu, path, cx, cy in gus:
        px, py = PAD + (cx - x0) * s, TOP + (y1 - cy) * s
        o.append(f'<text x="{px:.1f}" y="{py - 8:.1f}" font-size="12.5" font-weight="700" text-anchor="middle" fill="#1b1f24" '
                 f'stroke="#fff" stroke-width="3" paint-order="stroke">{gu}</text>')
    # 오른쪽 범례 · 숫자
    lx, ly = W - SIDE + 10, TOP + 10
    o.append(f'<text x="{lx}" y="{ly}" font-size="15" font-weight="700" fill="#1b1f24">평당가 중앙값(만 원)</text>')
    labels = [f"{BREAKS[0]:,} 미만"] + [f"{a:,} ~ {b:,}" for a, b in zip(BREAKS, BREAKS[1:])] + [f"{BREAKS[-1]:,} 이상"]
    cnt = [0] * len(COLORS)
    few = 0
    for d in dongs:
        if d[3] >= 5:
            cnt[klass(d[4])] += 1
        else:
            few += 1
    for i, (lab, colr) in enumerate(zip(labels, COLORS)):
        y = ly + 18 + i * 28
        o.append(f'<rect x="{lx}" y="{y}" width="30" height="20" fill="{colr}" stroke="#c9ced6"/>')
        o.append(f'<text x="{lx + 40}" y="{y + 15}" font-size="14" fill="#1b1f24">{lab}</text>')
        o.append(f'<text x="{W - PAD}" y="{y + 15}" font-size="13" text-anchor="end" fill="#555">{cnt[i]}곳</text>')
    y = ly + 18 + len(COLORS) * 28
    o.append(f'<rect x="{lx}" y="{y}" width="30" height="20" fill="url(#few)" stroke="#c9ced6"/>')
    o.append(f'<text x="{lx + 40}" y="{y + 15}" font-size="14" fill="#1b1f24">아파트 거래 5건 미만</text>')
    o.append(f'<text x="{W - PAD}" y="{y + 15}" font-size="13" text-anchor="end" fill="#555">{few}곳</text>')
    top = sorted([d for d in dongs if d[3] >= 5], key=lambda d: -d[4])[:5]
    y += 56
    o.append(f'<text x="{lx}" y="{y}" font-size="15" font-weight="700" fill="#1b1f24">평당가 높은 동 다섯</text>')
    for i, d in enumerate(top):
        o.append(f'<text x="{lx}" y="{y + 24 + i * 22}" font-size="13.5" fill="#1b1f24">{d[2]} {d[1]}</text>'
                 f'<text x="{W - PAD}" y="{y + 24 + i * 22}" font-size="13.5" text-anchor="end" fill="#1b1f24">{int(d[4]):,} · {d[3]}건</text>')
    if picks:
        y += 24 + 5 * 22 + 24
        o.append(f'<rect x="{lx}" y="{y - 14}" width="30" height="18" fill="none" stroke="#1e5bb8" stroke-width="3"/>'
                 f'<text x="{lx + 40}" y="{y}" font-size="13.5" fill="#1b1f24">파랑 테두리 = 원본과 맞대 본 동 셋</text>')
    o.append(f'<text x="{PAD}" y="{H - 34}" font-size="12" fill="#666">자료: 국토교통부 아파트 매매 실거래가(공공데이터포털 API) · 소상공인시장진흥공단 상가(상권)정보 2026-09 · '
             f'행정동 경계 vuski/admdongkor 2026-10-01(CC BY 4.0)</text>')
    o.append(f'<text x="{PAD}" y="{H - 14}" font-size="12" fill="#666">거래에는 좌표가 없어 같은 지번(57%) · 가장 가까운 지번(43%)의 가게로 행정동을 붙였어요 · '
             f'그린 날 {date.today():%Y-%m-%d} · PostGIS → dbt → 이 그림</text>')
    o.append('</svg>')
    OUT.mkdir(parents=True, exist_ok=True)
    svg = OUT / "seoul-admdong-price-map.svg"
    svg.write_text("\n".join(o), encoding="utf-8")
    chrome = sorted(glob.glob(str(Path.home() / ".cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")))
    png = OUT / "seoul-admdong-price-map.png"
    page = OUT / "_map.html"
    page.write_text(f'<html><body style="margin:0;background:#fff"><img src="file://{svg}" width="{W}"></body></html>')
    subprocess.run([chrome[-1], "--no-sandbox", "--allow-file-access-from-files", f"--screenshot={png}",
                    f"--window-size={W},{H}", "--hide-scrollbars", f"file://{page}"], capture_output=True, timeout=90)
    page.unlink()
    print(f"썼음: {svg} · {png} ({png.stat().st_size // 1024} KB) · 동 {len(dongs)} · 구 {len(gus)}")


if __name__ == "__main__":
    main()
