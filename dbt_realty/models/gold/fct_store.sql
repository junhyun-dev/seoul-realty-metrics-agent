-- 가게 하나 = 행 하나(소상공인시장진흥공단 상가(상권)정보 2026-09-30 서울). 날짜 칸이 없어서 받은 판의 날짜를 칸으로 둬요.
select
    store_id,
    sgg_cd,
    adm_cd,
    cat1_nm,
    date '2026-09-30' as snapshot_date
from {{ ref('slv_store') }}
