-- 법정동(구 · 이름) 하나 = 행 하나 → 가게가 가장 많이 속한 행정동과 그 몫(지번으로 못 찾을 때 씀).
with c as (
    select sgg_cd, legal_nm, adm_cd, count(*) as n
    from {{ ref('slv_store') }} group by 1, 2, 3
)
select distinct on (sgg_cd, legal_nm)
    sgg_cd, legal_nm, adm_cd, n as stores,
    round(n::numeric / sum(n) over (partition by sgg_cd, legal_nm), 3) as share
from c
order by sgg_cd, legal_nm, n desc, adm_cd
