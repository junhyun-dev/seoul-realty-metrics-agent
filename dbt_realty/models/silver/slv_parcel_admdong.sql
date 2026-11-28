{{ config(indexes=[{"columns": ["sgg_cd", "legal_nm", "jibun_main"]}]) }}
-- 지번(구 · 법정동 이름 · 본번 · 부번) 하나 = 행 하나 → 그 지번 위 가게가 가장 많이 속한 행정동.
-- 실거래가에는 좌표 · 행정동이 없어서, 같은 지번에 있는 가게의 행정동을 빌려 써요.
select distinct on (sgg_cd, legal_nm, jibun_main, jibun_sub)
    sgg_cd, legal_nm, jibun_main, jibun_sub, adm_cd, count(*) as stores
from {{ ref('slv_store') }}
where jibun_main is not null
group by sgg_cd, legal_nm, jibun_main, jibun_sub, adm_cd
order by sgg_cd, legal_nm, jibun_main, jibun_sub, count(*) desc, adm_cd
