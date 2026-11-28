-- 매매 거래 하나 = 행 하나(해제된 거래도 지우지 않고 표시만). 지표 층(MetricFlow)이 이 표 위에서 지표를 셈해요.
-- 지표마다 무엇을 빼는지(해제 등)는 _semantic.yml의 filter에 한 번만 적어요 — 이 표는 거르지 않아요.
select
    t.trade_id,
    t.deal_date,
    t.sgg_cd,
    t.adm_cd,
    case t.kind when 'apt' then '아파트' when 'rh' then '연립다세대' end as housing_kind,
    t.umd_nm as legal_dong_nm,
    t.match_method,
    t.amount_manwon,
    t.area_m2,
    t.price_per_pyeong,
    -- 전용면적 구간: 85㎡는 주택법의 국민주택규모(주거전용 85㎡ 이하) · 60㎡는 흔히 쓰는 소형 구분
    case when t.area_m2 <= 60 then '60㎡ 이하'
         when t.area_m2 <= 85 then '60㎡ 초과 85㎡ 이하'
         else '85㎡ 초과' end as area_band,
    t.build_year,
    t.is_canceled,
    t.dealing_gbn = '직거래' as is_direct,
    t.buyer_gbn,
    t.seller_gbn,
    t.buyer_gbn <> '개인' as is_non_individual_buyer
from {{ ref('slv_trade_located') }} t
