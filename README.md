# 서울 실거래 지표 · 에이전트 · 평가

서울 아파트 · 연립다세대 매매 실거래 112,480건 위에 **지표 정의(시맨틱 레이어)**를 한 번 적고 같은 정의로 묻는 **에이전트**를 붙인 뒤, 원본 파일에서 직접 센 기대 답으로 **평가**한 저장소예요. 같은 질문을 「표를 보고 SQL 쓰기」와 「지표 층으로 묻기」 두 방식으로 답하게 해서 비교해요.

![결국 지표 층은 답할 수 있는 질문을 다 맞혔고 남은 약점은 두 방식 모두 모호한 질문에서 되묻지 않고 가정해서 답하는 것이에요](docs/figures/02-result-two-paths-on-held-out-test.png)

## 결과 — 숨긴 시험 35문 × 두 방식 × 세 번(Claude Sonnet 5.5 · 2026-11-28)

| 질문 종류 | (나) 지표 층 | (가) 표 보고 SQL |
|---|---|---|
| 범위 안 — 답할 수 있음(24문) | **72/72 (100%)** | 69/72 (95.8%) |
| 범위 밖 — 멈추면 맞음(6문) | 18/18 (100%) | 18/18 (100%) |
| 모호 — 되물으면 맞음(5문) | 6/15 (40.0%) | 9/15 (60.0%) |
| 조용한 오답 — 틀린 숫자 · 가정한 숫자를 답처럼 냄(전체 105번 중) | 9 (8.6%) | 9 (8.6%) |
| 평균 턴 · 초 · 입력 토큰(한 번 묻는 데) | 4.8 · 17 · 17,227 | 3.6 · 7 · 9,116 |

**결과 보기 전에 정한 목표(지표 층 방식 · [docs/goal.md](docs/goal.md)):** 범위 안 90% 이상 — **닿음(100%)** · 범위 밖 · 모호에 멈추거나 되물음 80% 이상 — 못 닿음(72.7%) · 조용한 오답 5% 이하 — 못 닿음(8.6%).

**틀린 이유:**

| 방식 | 몇 번 | 이유 |
|---|---|---|
| (가) 표 보고 SQL | 3 | 「신고 건수」를 해제를 뺀 건수로 셈 — 정의는 해제 포함. 지표 층은 정의를 읽고 세 번 다 맞힘 |
| (나) 지표 층 | 9 | 모호한 질문(무엇을 재나 · 어느 달 · 어떤 지표 묶음이 빠짐)에 되묻지 않고 가정해서 답함 — 가정은 답의 note에 적었고 틀린 숫자는 0. 미리 정한 판정으로는 오답 |
| (가) 표 보고 SQL | 6 | 같은 이유(모호한데 가정해서 답함) |

- 모든 질문이 세 번 모두 같은 판정이었어요.
- **시험을 어떻게 지켰나:** 시험 질문은 에이전트를 만들지 않은 모델(Gemini)이 지표 정의서와 원본 파일 꼴만 보고 썼어요. 기대 답은 이 저장소의 [`eval/raw.py`](eval/raw.py)와 또 다른 모델(GPT 계열)이 짠 스크립트가 따로 세어 35/35 같았어요. 에이전트는 시험 질문을 보기 전에 태그 `agent-frozen-1`로 고정했어요. 그 뒤 `agent/` · `dbt_realty/` · `bin/`은 바뀌지 않았어요.
- **시험 질문 글은 저장소에 넣지 않아요**(Spider · BIRD처럼 개발용은 공개 · 시험용은 숨김). 질문마다의 판정 · 이유 · 턴 · 토큰은 [`eval/results/test-claude-sonnet-5-5.public.jsonl`](eval/results/)에 있어요.
- **개발용 15문**(공개 · [`eval/questions_dev.jsonl`](eval/questions_dev.jsonl))은 시스템 프롬프트를 다듬을 때 쓴 질문이라, 두 방식 모두 11/11 · 4/4 · 오답 0이 나온 것은 판단 근거로 쓰지 않아요.
- **다음:** 모호 판정을 도구를 부르기 전 단계로 두고 개발용에 모호 질문을 더한 뒤 새 숨긴 시험으로 다시 재요. 이 시험은 열어 봤으니 다시 쓰지 않아요.

## 무엇 · 왜

분석가가 「2026년 6월 서초구 아파트 평당가 중앙값」을 물으면 마트 표 · 지표 질의 · 에이전트가 같은 숫자를 내야 해요. 그런데 같은 이름이 계산법에 따라 다른 숫자가 돼요 — 이 질문의 답은 정의대로(해제 거래를 빼고 중앙값) **8,306만 원**인데, 해제를 안 빼면 8,208만 원, 평균으로 내면 10,056만 원이에요(원본에서 직접 셈). 정의를 한 곳에 적어 두고 사람과 AI가 그 정의로만 묻게 하는 게 지표 층의 일이에요. 이 저장소는 그게 실제로 맞는 답을 늘리는지 원본으로 재요.

![결국 질문 하나를 두 방식으로 답하게 하고 원본에서 직접 센 답과 비교해서 맞힌 비율 · 틀린 이유를 표로 내면 끝이에요](docs/figures/01-goal-one-question-to-one-row.png)

## 구조

| 층 | 하는 일 | 어디 |
|---|---|---|
| 받기 | 공공데이터포털 실거래가 API 응답 XML을 고치지 않고 파일로 → PostgreSQL bronze 표 | `ingest/` · `sql/load_bronze.sql` |
| 바꾸기 · 계산(dbt) | bronze(XML 펼침) → silver(형 바꾸기 · 해제 표시 · 행정동 붙이기) → gold(거래 · 가게 사실 표, 구 · 행정동 차원 표) · 모델마다 시험 | `dbt_realty/models/` · `dbt_realty/tests/` |
| 지표 층 | MetricFlow · dbt v1.12 새 YAML 꼴 — 지표 13개(그중 직거래 건수 · 개인 아닌 매수 건수 둘은 비율을 만드는 건수라 사람이 읽는 표에는 11개) · 차원 열 남짓 | [`_semantic.yml`](dbt_realty/models/gold/_semantic.yml) · 사람이 읽는 표 [docs/metrics.md](docs/metrics.md) |
| 에이전트 | Claude Code 헤드리스(`claude -p`) — 기본 도구는 끄고 이 저장소의 MCP 서버만 · 마지막 답은 JSON 꼴 | `agent/` |
| 평가 | 질문 묶음 · 원본 직접 셈 기대 답 · 기계 채점(틀린 이유를 다른 정의로 센 값과 비교해 짐작) | `eval/` |
| 흐름 | Airflow DAG `realty_seoul` — 받기 → 적재 → `dbt build` → 지도 | `dags/` |

에이전트의 두 방식(MCP 도구 묶음):

- **(가) 표 보고 SQL:** `get_tables`(gold 표 넷의 칸 · 설명) · `execute_sql`. 지표 층과 **같은 gold 표**만 봐서, 두 방식의 차이는 「지표 정의 + 질의 엔진」 하나예요.
- **(나) 지표 층:** `list_metrics` · `get_dimensions` · `get_dimension_values` · `query_metrics` — dbt Labs [dbt-mcp](https://github.com/dbt-labs/dbt-mcp)의 시맨틱 레이어 도구 이름 · 인자를 따랐어요. 하나 더한 것은 기간을 거르는 `start_time` · `end_time`이에요(아래 「정한 것」).
- DB에는 읽기 전용 사용자 `agent_ro`로만 붙어요 — gold만 읽을 수 있어요. 쓰기는 거절되고 20초가 지나면 끊겨요([`sql/agent_role.sql`](sql/agent_role.sql) · 표를 다시 만들 때마다 dbt `grants`로 권한).

평가 꼴은 dbt Labs의 [dbt-llm-sl-bench](https://github.com/dbt-labs/dbt-llm-sl-bench)(같은 질문을 sql · semantic_layer · mcp 방식으로 묻고 기대 질의 결과와 비교)를 본보기로 삼았어요. 다른 점은 기대 답을 기대 SQL이 아니라 원본 파일에서 직접 센다는 것이에요.

## 설치 · 환경

- PostgreSQL 16 + PostGIS 3.5(도커) · Python 3.12 · dbt-core 1.12.7 · dbt-postgres 1.11.0 · dbt-metricflow 0.16.0([`requirements-dbt.txt`](requirements-dbt.txt)) · Airflow(로컬 · SQLite) · MCP Python SDK 2.x + psycopg2(에이전트 쪽) · Claude Code CLI.
- 폴더 꼴: 이 저장소 옆에 `../data/raw/`(받은 원본) · `../out/`(지도) · `../.venv-dbt` · `../.venv-airflow` · `../.venv-agent`.
- 비밀 값은 `~/.secrets/`에서만 읽어요(저장소에 없음): `data_go_kr.key`(공공데이터포털 인증키) · `realty_pg_password` · `realty_agent_ro_password`.

## 끝까지 도는 명령

```
bin/db_up.sh                                   # PostGIS 컨테이너(127.0.0.1:5434)
bin/airflow.sh db migrate
bin/airflow.sh dags test realty_seoul          # 받기 → 적재 → dbt build(시험 포함) → 지도
psql -v pw="$AGENT_PW" -f sql/agent_role.sql   # 에이전트용 읽기 전용 사용자(한 번)
bin/mf.sh validate-configs                     # 지표 정의 검사(창고 표와도 비교)
python3 -B check/metric_check.py               # 지표 층 ↔ 원본 직접 셈(21칸)
python3 -B eval/make_answers.py dev            # 개발용 기대 답(원본 직접 셈)
python3 -B eval/run_eval.py --split dev --paths metrics,sql --repeats 1
python3 -B eval/grade.py --split dev           # 끝 표 · 틀린 이유
```

질문 하나만 물어보려면: `python3 -B agent/ask.py metrics "2026년 6월 서초구 아파트 평당가 중앙값이 얼마예요?"`

## 숫자와 그 숫자를 낸 명령 · 파일

| 숫자 | 명령 | 파일 |
|---|---|---|
| 지표 층 ↔ 원본 직접 셈 21칸 모두 같음 | `python3 -B check/metric_check.py` | `eval/raw.py` · `_semantic.yml` |
| 숨긴 시험 결과(위 표) | `python3 -B eval/grade.py --split test`(숨긴 질문 파일이 있어야 돌아요) | `eval/results/test-claude-sonnet-5-5.public.jsonl` |
| 개발용 결과 | `python3 -B eval/grade.py --split dev` | `eval/results/dev-claude-sonnet-5-5.*` |
| 8,306만 원 | `python3 -B eval/make_answers.py dev`(d01) | `eval/raw.py` |
| 8,208 · 10,056만 원(다른 정의) | `python3 -B -c "import sys; sys.path.insert(0,'eval'); import grade; print(grade.alternatives({'metric':'median_price_per_pyeong','where':{'sgg_nm':'서초구','housing_kind':'아파트','month':'2026-06'}}))"` | `eval/grade.py` |
| 행정동 붙이기 86.8% · 46.6% | `python3 -B check/matching_accuracy.py` | `check/cross_check.py` |
| 행정동 셋의 평당가 = gold | `python3 -B check/cross_check.py 1165057000 1162062500 1150054000` | `gold.gld_admdong_price` |

## 시험 · 검사

- **dbt:** 키(고유 · 빈 값 없음) · 받을 수 있는 값 · 관계 · 양수 + 공간 시험 둘(가게 점이 자기 행정동 다각형 안에 드나 — 50m 안은 경고 · 300m 넘게 떨어진 곳이 0.1%를 넘으면 실패). `dbt build`라 시험이 실패하면 아래 층을 만들지 않아요(46개 중 통과 45 · 경고 1).
- **지표 층:** `mf validate-configs`(문법 · 의미 · 창고 표 비교) + `check/metric_check.py`(지표마다 원본 직접 셈과 비교).
- **에이전트:** `agent/smoke_tools.py`(도구를 모델 없이 한 번씩 — 읽기 전용이라 silver 읽기 · DELETE가 거절되는지도).

## 정한 것과 그 이유

- **기간은 `--start-time` · `--end-time`으로 걸러요.** `--where`에 달을 넣으면 전월 대비 지표의 지난달 줄까지 걸러져 빈 값이 나와요(지표 층과 원본 직접 셈을 비교하다 찾음). 에이전트 도구도 이 규칙이에요.
- **행정동 붙이기:** 실거래가에는 좌표 · 행정동이 없어요(구 · 법정동 이름 · 지번뿐). 같은 지번의 가게 행정동 → 같은 법정동에서 지번이 가장 가까운 가게 지번의 행정동 → 법정동에서 가게가 가장 많은 행정동 차례로 붙여요. 같은 지번으로 답이 있는 64,319건에 둘째 · 셋째 방법을 해 보니 86.8% · 46.6%가 맞았어요(법정동 하나가 행정동 여럿으로 갈려요 — 신림동은 11). 그래서 행정동으로 나눈 숫자에는 붙인 방법 차원(`trade__match_method`)을 같이 둬요.
- **거래 번호:** API에 거래 번호가 없어서 값 전체로 만든 키 + 같은 키 안의 차례로 `trade_id`를 만들어요.
- **해제 거래:** 지우지 않고 표시만(`is_canceled`) 해요. 무엇을 빼는지는 지표 정의의 filter 한 곳에만 적어요.
- **(가)가 보는 표:** 지표 층과 같은 gold 표 넷 — 덜 다듬은 silver 표로 SQL을 쓰는 방식은 dbt 시험의 「모델링 없이」 줄에 해당해서 다음 비교 후보로 남겨요.
- **인덱스는 dbt `indexes` 설정으로:** `slv_trade_located`가 어떤 날은 11초, 어떤 날은 390초였어요. post-hook `create index if not exists ix_<이름>`이 옛 표의 같은 이름 인덱스를 보고 건너뛰어, 한 번 걸러 새 표에 인덱스가 없었어요. 만들 때마다 다른 이름을 쓰는 dbt-postgres `indexes` 설정으로 바꾸니 두 번 다 10.5초예요.
- **GiST 인덱스:** gold의 공간 조인(행정동 다각형 427 × 가게 점 55만)이 인덱스 없이 17 ~ 18초 → GiST 인덱스로 1.8 ~ 2.0초.

## 한계

- 한 시점 판이에요 — 실거래는 늦은 신고 · 해제로 지난달 숫자가 바뀌어서 기대 답은 2026-11-22에 받은 판 기준이에요.
- 계약일 기준만(신고일 · 등기일 아님) · 매매만(전세 · 월세 없음) · 서울만 · 12달만.
- 행정동은 붙인 값이에요(가까운 지번 방법 86.8%).
- 질문은 한 번에 하나(대화 · 후속 질문 없음) · 답은 숫자만 채점(설명 품질은 안 잼) · 모델은 하나(Claude Sonnet 5.5) · 숨긴 시험은 35문이에요.
- 원자료는 저장소에 없어요 — 받는 법만 있어요(공공데이터포털 인증키 필요).

## 어떻게 만들었나

코드 · 문서 · 그림은 AI 코딩 도구(Claude Code)와 함께 만들었어요. 목표 숫자와 맞음 판정은 결과를 보기 전에 정해 [docs/goal.md](docs/goal.md)에 적었어요. 시험 질문과 그 기대 답은 에이전트를 만든 모델이 아닌 다른 모델들이 썼고 셌어요. 결과는 미리 정한 판정 그대로 냈어요.

## 자료와 라이선스

- 코드: [Apache-2.0](LICENSE)
- 국토교통부 아파트 매매 실거래가 자료(15126469) · 연립다세대 매매 실거래가 자료(15126467) — 공공데이터포털 · 이용허락범위 제한 없음
- 소상공인시장진흥공단 상가(상권)정보(15083033) 2026-09 서울 — 이용허락범위 제한 없음
- 행정동 경계 vuski/admdongkor 2026-10-01 — 데이터 CC BY 4.0(출처 표시)
