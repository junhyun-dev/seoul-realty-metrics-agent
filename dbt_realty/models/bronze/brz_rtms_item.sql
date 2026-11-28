-- 응답 XML의 <item> 하나 = 행 하나로 펼치기만 해요(값은 글자 그대로 · 고치지 않음)
select
    r.kind, r.sgg_cd as file_sgg_cd, r.deal_ym, r.page, x.item_no,
    x.sgg_cd, x.umd_nm, x.jibun, x.apt_nm, x.mhouse_nm, x.house_type, x.apt_dong,
    x.deal_amount, x.deal_year, x.deal_month, x.deal_day,
    x.exclu_use_ar, x.land_ar, x.floor, x.build_year,
    x.dealing_gbn, x.cdeal_type, x.cdeal_day, x.buyer_gbn, x.sler_gbn, x.rgst_date
from {{ source('bronze', 'rtms_raw') }} r,
xmltable('/response/body/items/item' passing r.body columns
    item_no for ordinality,
    sgg_cd text path 'sggCd', umd_nm text path 'umdNm', jibun text path 'jibun',
    apt_nm text path 'aptNm', mhouse_nm text path 'mhouseNm', house_type text path 'houseType',
    apt_dong text path 'aptDong',
    deal_amount text path 'dealAmount', deal_year text path 'dealYear',
    deal_month text path 'dealMonth', deal_day text path 'dealDay',
    exclu_use_ar text path 'excluUseAr', land_ar text path 'landAr',
    floor text path 'floor', build_year text path 'buildYear',
    dealing_gbn text path 'dealingGbn', cdeal_type text path 'cdealType', cdeal_day text path 'cdealDay',
    buyer_gbn text path 'buyerGbn', sler_gbn text path 'slerGbn', rgst_date text path 'rgstDate'
) x
