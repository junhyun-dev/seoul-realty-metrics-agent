-- 거래마다 행정동을 붙여요(실거래가에는 좌표 · 행정동이 없어요):
--   ① parcel        같은 지번에 있는 가게의 행정동
--   ② near_parcel   같은 법정동에서 지번 본번이 가장 가까운 가게 지번의 행정동
--   ③ legal_dong    같은 법정동에서 가게가 가장 많은 행정동
--   ④ none          못 찾음
-- 11/22 채점: ①로 답이 있는 64,319건에 ②를 해 보면 86.8%가 맞고 ③은 46.6%예요(법정동 하나가 행정동 여럿으로 갈림 — 신림동 11).
select
    t.*,
    coalesce(p.adm_cd, n.adm_cd, l.adm_cd) as adm_cd,
    case when p.adm_cd is not null then 'parcel'
         when n.adm_cd is not null then 'near_parcel'
         when l.adm_cd is not null then 'legal_dong'
         else 'none' end as match_method
from {{ ref('slv_trade') }} t
left join {{ ref('slv_parcel_admdong') }} p
       on p.sgg_cd = t.sgg_cd and p.legal_nm = t.umd_nm
      and p.jibun_main = t.jibun_main and p.jibun_sub = t.jibun_sub
left join lateral (
    select q.adm_cd from {{ ref('slv_parcel_admdong') }} q
    where p.adm_cd is null and t.jibun_main is not null
      and q.sgg_cd = t.sgg_cd and q.legal_nm = t.umd_nm
    order by abs(q.jibun_main - t.jibun_main), abs(q.jibun_sub - t.jibun_sub), q.adm_cd
    limit 1
) n on true
left join {{ ref('slv_legal_admdong') }} l
       on l.sgg_cd = t.sgg_cd and l.legal_nm = t.umd_nm
