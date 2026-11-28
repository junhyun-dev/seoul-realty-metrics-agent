-- bronze 넣기 — 받은 파일을 고치지 않고 표에 그대로 올려요(다시 돌려도 같은 결과).
-- 파일은 컨테이너의 /data(읽기 전용으로 붙임)에서 PostgreSQL이 직접 읽어요.
\set ON_ERROR_STOP on
create schema if not exists bronze;

-- ① 실거래가 응답 XML — 파일 하나 = 행 하나(종류 · 구 · 달 · 쪽)
create table if not exists bronze.rtms_raw (
    kind text not null, sgg_cd text not null, deal_ym text not null, page int not null,
    body xml not null, file_path text not null, loaded_at timestamptz not null default now(),
    primary key (kind, sgg_cd, deal_ym, page));
create temp table files as
select k as kind, g as sgg_cd, left(f, 6) as deal_ym, substring(f from '_p(\d+)\.xml')::int as page, p
from (select k from pg_ls_dir('/data/raw/rtms') k where k in ('apt', 'rh')) a
cross join lateral (select g from pg_ls_dir('/data/raw/rtms/' || k) g) b
cross join lateral (select f, '/data/raw/rtms/' || k || '/' || g || '/' || f as p
                    from pg_ls_dir('/data/raw/rtms/' || k || '/' || g) f where f like '%.xml') c;
-- 파일이 사라진 쪽(다시 받아 쪽 수가 준 달)은 표에서도 지워요
delete from bronze.rtms_raw r
where not exists (select 1 from files f where (f.kind, f.sgg_cd, f.deal_ym, f.page) = (r.kind, r.sgg_cd, r.deal_ym, r.page));
insert into bronze.rtms_raw (kind, sgg_cd, deal_ym, page, body, file_path)
select kind, sgg_cd, deal_ym, page, xmlparse(document pg_read_file(p)), p from files
on conflict (kind, sgg_cd, deal_ym, page)
do update set body = excluded.body, file_path = excluded.file_path, loaded_at = now();

-- ② 상가(상권)정보 서울 CSV — 칸 39개를 글자 그대로(이름만 영어로 · 차례는 원본과 같음)
drop table if exists bronze.store;
create table bronze.store (
    store_id text, store_nm text, branch_nm text, cat1_cd text, cat1_nm text, cat2_cd text, cat2_nm text,
    cat3_cd text, cat3_nm text, ksic_cd text, ksic_nm text, sido_cd text, sido_nm text, sgg_cd text, sgg_nm text,
    adm_cd text, adm_nm text, legal_cd text, legal_nm text, jibun_cd text, land_div_cd text, land_div_nm text,
    jibun_main text, jibun_sub text, jibun_addr text, road_cd text, road_nm text, bldg_main text, bldg_sub text,
    bldg_mgmt_no text, bldg_nm text, road_addr text, old_zip text, new_zip text, dong_info text, floor_info text,
    ho_info text, lon text, lat text);
copy bronze.store from '/data/raw/seoul-202609.csv' with (format csv, header true);

-- ③ 행정동 경계 GeoJSON(vuski/admdongkor 2026-10-01) — 다각형 하나 = 행 하나(속성 · 도형 JSON 그대로)
drop table if exists bronze.admdong;
create table bronze.admdong as
select f -> 'properties' as props, (f -> 'geometry')::text as geom_json
from jsonb_array_elements(pg_read_file('/data/raw/admdong-20261001.geojson')::jsonb -> 'features') f;

select 'rtms_raw' t, count(*) from bronze.rtms_raw
union all select 'store', count(*) from bronze.store
union all select 'admdong', count(*) from bronze.admdong;
