-- 거래 하나 = 행 하나. 글자를 숫자 · 날짜로 바꾸고, 해제된 거래에 표시를 붙여요(지우지는 않음).
-- API에는 거래 번호가 없어서, 값 전체로 만든 키 + 같은 키 안의 차례로 trade_id를 만들어요.
with typed as (
    select
        kind, sgg_cd, trim(umd_nm) as umd_nm, nullif(trim(jibun), '') as jibun,
        coalesce(nullif(trim(apt_nm), ''), nullif(trim(mhouse_nm), '')) as bldg_nm,
        nullif(trim(house_type), '') as house_type, nullif(trim(apt_dong), '') as apt_dong,
        replace(trim(deal_amount), ',', '')::int as amount_manwon,
        make_date(deal_year::int, deal_month::int, deal_day::int) as deal_date,
        deal_ym,
        trim(exclu_use_ar)::numeric as area_m2,
        nullif(trim(floor), '')::int as floor,
        nullif(trim(build_year), '')::int as build_year,
        trim(cdeal_type) = 'O' as is_canceled,
        nullif(trim(dealing_gbn), '') as dealing_gbn,
        nullif(trim(buyer_gbn), '') as buyer_gbn,     -- 개인 · 법인 · 공공기관 · 기타(11/28 더함 · 거래 번호 키에는 안 넣음)
        nullif(trim(sler_gbn), '') as seller_gbn
    from {{ ref('brz_rtms_item') }}
),
parsed as (
    select *,
        (regexp_match(jibun, '^(\d+)(?:-(\d+))?$'))[1]::int as jibun_main,
        coalesce((regexp_match(jibun, '^(\d+)(?:-(\d+))?$'))[2]::int, 0) as jibun_sub,
        md5(concat_ws('|', kind, sgg_cd, umd_nm, jibun, bldg_nm, apt_dong, deal_date,
                      amount_manwon, area_m2, floor, is_canceled)) as natural_key
    from typed
)
select
    natural_key || '-' || row_number() over (partition by natural_key order by deal_ym) as trade_id,
    kind, sgg_cd, umd_nm, jibun, jibun_main, jibun_sub, bldg_nm, house_type, apt_dong,
    deal_date, deal_ym, amount_manwon, area_m2, floor, build_year, dealing_gbn, is_canceled,
    buyer_gbn, seller_gbn,
    round(amount_manwon / (area_m2 / 3.305785), 1) as price_per_pyeong   -- 만 원 / 전용 3.3㎡
from parsed
