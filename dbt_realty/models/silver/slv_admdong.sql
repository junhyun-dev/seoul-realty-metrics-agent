{{ config(indexes=[{"columns": ["geom"], "type": "gist"}]) }}
-- 서울 행정동 다각형 하나 = 행 하나(4326 · 경도 위도)
select
    props ->> 'adm_cd2' as adm_cd,
    split_part(props ->> 'adm_nm', ' ', 3) as adm_nm,
    props ->> 'sgg' as sgg_cd,
    props ->> 'sggnm' as sgg_nm,
    st_multi(st_setsrid(st_geomfromgeojson(geom_json), 4326)) as geom
from {{ source('bronze', 'admdong') }}
where props ->> 'sido' = '11'
