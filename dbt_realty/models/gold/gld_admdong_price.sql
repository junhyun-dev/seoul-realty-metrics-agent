-- 서울 행정동 하나 = 행 하나: 해제 안 된 매매의 평당가 중앙값(만 원 / 전용 3.3㎡) · 거래 수 · 가게 수.
-- 가게 수는 둘로 세요 — 가게 파일의 행정동 코드로(by_code) · 점이 다각형 안에 드나로(by_space · 공간 조인).
with t as (
    select adm_cd, kind, price_per_pyeong
    from {{ ref('slv_trade_located') }}
    where not is_canceled and adm_cd is not null
),
price as (
    select adm_cd,
        count(*) filter (where kind = 'apt') as apt_n,
        percentile_cont(0.5) within group (order by price_per_pyeong) filter (where kind = 'apt') as apt_median_ppp,
        count(*) filter (where kind = 'rh') as rh_n,
        percentile_cont(0.5) within group (order by price_per_pyeong) filter (where kind = 'rh') as rh_median_ppp
    from t group by adm_cd
),
by_code as (select adm_cd, count(*) as n from {{ ref('slv_store') }} group by adm_cd),
by_space as (
    select a.adm_cd, count(s.*) as n
    from {{ ref('slv_admdong') }} a
    join {{ ref('slv_store') }} s on st_contains(a.geom, s.geom)
    group by a.adm_cd
)
select
    a.adm_cd, a.adm_nm, a.sgg_cd, a.sgg_nm,
    coalesce(p.apt_n, 0) as apt_n, round(p.apt_median_ppp::numeric, 0) as apt_median_ppp,
    coalesce(p.rh_n, 0) as rh_n, round(p.rh_median_ppp::numeric, 0) as rh_median_ppp,
    coalesce(c.n, 0) as stores_by_code, coalesce(s.n, 0) as stores_by_space,
    a.geom
from {{ ref('slv_admdong') }} a
left join price p using (adm_cd)
left join by_code c using (adm_cd)
left join by_space s using (adm_cd)
