-- 서울 구 하나 = 행 하나(25). 거래와 가게가 같은 「구」로 나뉘게 하는 공통 표예요.
select distinct sgg_cd, sgg_nm
from {{ ref('slv_admdong') }}
