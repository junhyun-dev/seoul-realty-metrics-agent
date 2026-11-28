-- 가게 점이 자기 행정동 다각형에서 300m 넘게 떨어진 곳이 0.1%를 넘으면 실패(코드나 좌표가 정말 틀림).
-- 11/22: 143곳(0.026%).
select count(*) as far_n
from {{ ref('slv_store') }} s
join {{ ref('slv_admdong') }} a using (adm_cd)
where not st_contains(a.geom, s.geom)
  and st_distance(a.geom::geography, s.geom::geography) > 300
having count(*) > 0.001 * (select count(*) from {{ ref('slv_store') }})
