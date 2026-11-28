-- 행정동을 못 붙인 거래가 2%를 넘으면 실패(지도에서 빠지는 거래)
select count(*) filter (where match_method = 'none') as none_n, count(*) as all_n
from {{ ref('slv_trade_located') }}
having count(*) filter (where match_method = 'none') > 0.02 * count(*)
