-- 에이전트가 쓰는 읽기 전용 사용자 — gold 표만 읽고, 쓰기는 못 하고, 오래 걸리는 질의는 20초에 끊어요.
-- 비밀번호는 psql 변수로만 받아요: psql -v pw="$AGENT_PW" -f sql/agent_role.sql (값은 ~/.secrets/realty_agent_ro_password)
-- 표마다 SELECT 권한은 dbt가 다시 만들 때마다 붙여요(dbt_project.yml의 +grants).
do $$ begin
    if not exists (select from pg_roles where rolname = 'agent_ro') then
        create role agent_ro login;
    end if;
end $$;
alter role agent_ro password :'pw';
alter role agent_ro set default_transaction_read_only = on;
alter role agent_ro set statement_timeout = '20s';
grant connect on database realty to agent_ro;
grant usage on schema gold to agent_ro;
