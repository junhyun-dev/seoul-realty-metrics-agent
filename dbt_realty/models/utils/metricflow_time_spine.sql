-- 날짜 하루 = 행 하나. MetricFlow가 시간으로 나누고 · 지난 달과 맞댈 때 쓰는 달력 표예요(dbt 문서 「MetricFlow time spine」).
{{ config(materialized='table', schema='gold') }}
select d::date as date_day
from generate_series(date '2020-01-01', date '2030-12-31', interval '1 day') as d
