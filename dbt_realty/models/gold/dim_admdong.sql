-- 서울 행정동 하나 = 행 하나(427) · 다각형은 빼고 이름과 구만.
select adm_cd, adm_nm, sgg_cd
from {{ ref('slv_admdong') }}
