{{ config(severity='warn') }}
-- 가게 점이 가게 파일에 적힌 행정동 다각형 밖에 있는 경우가 1%를 넘으면 경고.
-- 11/22 처음 돌림: 552,422곳 가운데 7,857곳(1.42%)이 밖 — 그 가운데 6,000곳은 경계에서 50m 안(좌표 · 경계 정밀도).
-- 그래서 실패는 아래 「300m 넘게 떨어진 곳」 시험이 맡고, 이 시험은 경고로 둬요.
select count(*) filter (where not st_contains(a.geom, s.geom)) as outside_n, count(*) as all_n
from {{ ref('slv_store') }} s
join {{ ref('slv_admdong') }} a using (adm_cd)
having count(*) filter (where not st_contains(a.geom, s.geom)) > 0.01 * count(*)
