{{ config(indexes=[{"columns": ["geom"], "type": "gist"}, {"columns": ["adm_cd"]}]) }}
-- 가게 하나 = 행 하나. 경도 · 위도로 점을 만들고, 행정동 코드를 경계 표와 같은 10자리로 맞춰요.
select
    store_id, store_nm, cat1_nm, cat2_nm, cat3_nm,
    sgg_cd, adm_cd || '00' as adm_cd, adm_nm, legal_cd, legal_nm,
    nullif(jibun_main, '')::int as jibun_main, coalesce(nullif(jibun_sub, '')::int, 0) as jibun_sub,
    st_setsrid(st_makepoint(lon::float8, lat::float8), 4326) as geom
from {{ source('bronze', 'store') }}
where sido_cd = '11'
