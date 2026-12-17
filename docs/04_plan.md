# 04. 개발 계획 (순서와 역할)

- 프로젝트: 복약 도우미
- 처음 만든 날: 2026-12-14
- 상태: **초안** (담당자는 12-14에 정함)
- 이 문서의 자리: **누가, 어떤 순서로, 어떤 파일을** 만드는지 정해요. 무엇을 만드는지는 `01_overview.md`, 이유는 `02_decisions.md`, 함수 이름과 모양은 `03_spec.md`에 있어요.

---

## 1. 일하는 방식 한 줄

**셋이 같이 쓰는 파일은 한 명이 먼저 한 번에 만들고, 그다음부터는 각자 자기 파일만 고친다.**

충돌은 두 사람이 같은 파일을 동시에 고칠 때 생겨요. 그래서 공용 파일은 한 번에 만들고, 나머지는 파일마다 주인을 한 명으로 정해요.

## 2. 담당

| 갈래 | 한 줄 역할 | 담당자 |
|---|---|---|
| 🅰 뼈대 + 에이전트 | 공용 파일을 만들고, 판정과 검색을 불러 답을 만드는 흐름과 채팅 화면, 합치기와 배포 | 서준 |
| 🅱 판정 | 약 이름 찾기와 "같이 먹어도 되나"를 DB로 계산 (LLM 안 씀) | 황승아 |
| 🅲 검색 | e약은요 설명 찾기(하이브리드 + Rerank), 약품 검색 화면, 로그인·내 정보 | 공석현 |

---

## 3. 순서

```
1. 각자 준비 (셋 다)
        ↓
2. 공용 뼈대 (🅰 혼자)
        ↓
3. 나눠서 개발 (🅰 에이전트 / 🅱 판정 / 🅲 검색)
        ↓
4. 합치기 (🅰 진행, 셋이 같이)
        ↓
5. 마무리 (🅰 배포 / 🅱 가벼운 평가 / 🅲 가벼운 검색 확인)
        ↓
6. 발표 준비 (셋이 같이)
```

### 사람별 할 일

| 순서 | 🅰 뼈대 + 에이전트 | 🅱 판정 | 🅲 검색 |
|---|---|---|---|
| **1. 각자 준비** | 내 컴퓨터 MySQL에 DB 넣기(`run_all.bat`), `.env`, Bedrock 호출 확인 | 같음 | 같음 |
| **2. 공용 뼈대** | **혼자 만들어 master에 올림** (4장 목록) | 기다리는 동안: 데모 약 30개 목록, `aliases.csv` 초안 | 기다리는 동안: `embed_easy.py` 준비. **뼈대가 올라오면 바로 첫 임베딩 실행** (오래 걸림) |
| **3. 나눠서 개발** | 에이전트 + 프롬프트(증상으로 약 찾기 포함, D-28), `/chat`, `verify`, 채팅 화면 | `resolve_drug`·`find_drug`, `check_dur`, `check_daily_dose`, `get_permit_text` | `search`·`search_drug_info`, `search_by_symptom`(🅱 `check_dur`가 끝난 뒤, D-28), 약품 검색 화면, 로그인·내 정보 |
| **4. 합치기** | **진행 담당.** 🅱 → 🅲 → 🅰 순서로 합치고, 빈 껍데기를 진짜 함수로 바꿔 처음부터 끝까지 돌려 봄 | 자기 부분 오류 고치기 | 자기 부분 오류 고치기 |
| **5. 마무리** | EC2 배포, 화면 다듬기 | 가벼운 평가 (7장) → 틀린 것 고치기 | 가벼운 검색 확인 (7장), README 초안. 시간이 남으면 매일 갱신 |
| **6. 발표 준비** | 아키텍처 설명 + 시연, 시연 영상 | 판정 설계 + 평가 숫자 | 데이터·검색 설명, README 완성 |

**이렇게 묶은 이유**
- 🅰: 공용 파일 → 에이전트 → 합치기 → 배포가 모두 **전체를 잇는 일**이에요. 공용 파일을 만든 사람이 끝까지 잡고 있어야 합칠 때 바로 답할 수 있어요.
- 🅱·🅲: **자기가 만든 걸 자기가 확인**해요. 틀린 이유를 가장 빨리 찾을 수 있어요.
- 로그인은 🅲가 맡아요. 🅰에 일이 몰리고, 🅲는 첫 임베딩이 도는 동안 기다리는 시간이 생기기 때문이에요.

---

## 4. 2번 공용 뼈대 (🅰) 체크리스트

뼈대 저장소(`MidasYoon/medhelper` 첫 커밋) 위에서 해요. **이 목록에 있는 파일은 2번이 끝난 뒤에는 셋이 합의해야만 고쳐요.**

- [x] `schemas/chat_schema.py`, `schemas/auth_schema.py`, `schemas/drug_schema.py`: `03_spec.md` 3장 ★ 반영 (`birth_year`, `level`, `item_seqs`, `grade`, `duration`, `has_easy`, `notices`, `Profile`에서 `age_group`·`save_consent` 지움)
- [x] `models/drug_model.py`: products, product_ingredients, product_dur, dur_rules, day_max_dose, drug_texts
- [x] `models/user_model.py`: users, search_logs
- [x] `requirements.txt`: `03_spec.md` 11장 패키지를 **한 번에** 추가 — `botocore[crt]`는 공석현이 더함, D-26
- [x] `main.py`: 라우터 4개 등록 (chat, drugs, auth, profile)
- [x] `.env.example`: `03_spec.md` 10장 변수 이름 (값은 비움)
- [x] `.gitignore`: `data/faiss_easy/` 추가
- [x] Tool 빈 껍데기 5개: 이름·입력은 `03_spec.md` 4장 그대로, 결과는 3-3 예시 JSON을 돌려줌 (`tools/drug_tools.py`, `tools/search_tools.py`)
- [x] 빈 폴더 자리: `rag/`, `agents/`, `data/`, `tests/`, `eval/`
- [x] `docs/01 ~ 04` + `CLAUDE.md` 올리기 — 공석현이 올림, D-26
- [ ] 브랜치 3개 만들기 (6장)
- [x] 팀에 "뼈대 올림" 알리기

**완료 기준:** 셋이 master를 받아서 `python main.py` → Swagger(`/docs`)가 열리고, 서버를 켤 때 `products 행 수 : 35179`가 찍혀요.

---

## 5. 파일 주인

| 파일·폴더 | 주인 |
|---|---|
| `main.py`, `core/`, `database/`, `schemas/`, `models/`, `requirements.txt`, `.env.example`, `.gitignore` | **공용** (2번 뒤에는 합의 + 🅰가 고침. 예외: `requirements.txt`의 `botocore[crt]` 추가는 공석현, D-26) |
| `agents/`, `services/verify.py`, `services/chat_service.py`, `routes/chat_route.py`, `frontend/src/pages/ChatPage.jsx`, `tests/test_agent.py`, `eval/agent_eval.py` (에이전트 Tool 호출 평가) | 🅰 |
| `services/name_resolver.py`, `services/judge_service.py`, `tools/drug_tools.py`, `data/aliases.csv`, `data/condition_keywords.yaml`, `data/query_mapping.yaml`, `tests/test_judge.py`, `tests/test_judge_cases.py`, `tests/test_resolver.py`, `tests/test_resolver_cases.py`, `eval/` 판정 평가 (`try_*.py`, `typo_cases.csv`) | 🅱 |
| `rag/`, `tools/search_tools.py`, `services/drug_service.py`, `routes/drug_route.py`, `frontend/src/pages/SearchPage.jsx`, `services/auth_service.py`, `services/profile_service.py`, `routes/auth_route.py`, `routes/profile_route.py`, `frontend/src/pages/LoginPage.jsx`, `tests/test_retriever.py`, `eval/search_eval.py`, `eval/search_cases.csv` (검색 평가) | 🅲 |
| `docs/`, `CLAUDE.md`, `README.md` | 결정이 생긴 사람이 고치고 셋에게 알림 |

- `frontend/`의 나머지 파일(`App.jsx`, `api/`, `components/` 등) 주인은 화면 작업 시작 때 정해요 (`02_decisions.md` 아직 정하지 않은 것).

남의 파일을 고쳐야 하면 **직접 고치지 않고 주인에게 부탁**해요.

---

## 6. Git 규칙

| 규칙 | 내용 |
|---|---|
| 브랜치 | `feat/agent`(🅰), `feat/judge`(🅱), `feat/search`(🅲). 2번 공용 뼈대는 `chore/base` |
| master | **직접 push 금지.** PR을 만들고 다른 한 명이 확인한 뒤 합쳐요 (예외: D-26) |
| 합치는 순서 | 2번 `chore/base` → (4번) `feat/judge` → `feat/search` → `feat/agent` |
| 자주 받기 | 하루를 시작할 때 master를 내 브랜치로 받아요(`git pull origin master`). 차이가 작을 때 맞춰야 충돌이 작아요 |
| 커밋 메시지 | `접두어: 내용` (feat, fix, chore, docs, test, refactor) |
| 올리지 않는 것 | `.env`, `data/faiss_easy/`, `__pycache__/`, `.venv/` |
| 이름·모양 바꾸기 | 함수 이름이나 입출력을 바꿀 때는 하루 끝 점검에서 합의하고, `docs/`를 먼저 고친 뒤 코드를 고쳐요 |

---

## 7. 단계별 완료 기준

| 순서 | 끝났다고 보는 때 |
|---|---|
| 1 | 셋 모두 MySQL에 `medhelper`가 있고(건수 6줄 + 테이블 8개), Nova·Titan·Rerank 호출에 성공 |
| 2 | 4장 완료 기준 |
| 3 🅰 | 빈 껍데기 Tool로 "판콜에이랑 타이레놀 같이 먹어도 돼?" → `find_drug` → `check_dur` 순서로 부르고 채팅 화면에 판정 카드가 나옴 (진짜 `find_drug`를 붙이면 "타이레놀"은 후보 선택을 먼저 거침) |
| 3 🅱 | `03_spec.md` 12장의 `check_dur`·`check_daily_dose`·`resolve_drug` 테스트 통과 (LLM 없이) |
| 3 🅲 | `search("타이레놀 몇 시간 간격", item_seq="202106092")` 상위에 사용법 글, Rerank를 끊어도 결과가 나옴, 약품 검색 화면에서 데모 약 상세가 나옴, 로그인·내 정보 저장 |
| 4 | 데모 시나리오 3개(`01_overview.md` 13장)가 처음부터 끝까지 돌아감 |
| 5 🅰 | EC2 주소로 데모 시나리오 3개가 돌아감 |
| 5 🅱 | 가벼운 평가: **금기 쌍 20개** 중 놓친 것 0개, **오타 20개** 중 후보 3개 안 정답 19개 이상 (95%) |
| 5 🅲 | 가벼운 검색 확인: **질문 20개**에서 맞는 글이 상위 5개 안에 드는지 눈으로 확인하고 숫자 하나(Recall@5)로 정리 |
| 6 | 리허설에서 데모 3개 성공, README 완성 |

**치명적 오류**(금기를 놓침, 화면 멈춤, 건강 정보 노출)는 찾는 즉시 고쳐요.

---

## 8. 누가 누구를 기다리나

| 기다리는 사람 | 기다리는 것 | 안 기다리는 방법 |
|---|---|---|
| 🅱·🅲 | 2번 공용 뼈대 | 데모 약 목록, 별칭 초안, 임베딩 코드 준비 |
| 🅰 (3번) | 🅱·🅲의 진짜 함수 | 빈 껍데기로 먼저 만들기, 채팅 화면부터 |
| 🅰 (4번) | 🅱·🅲가 끝남 | 먼저 끝난 쪽부터 하나씩 합치기 |
| 🅲 (3번) | 첫 임베딩 | 임베딩이 도는 동안 로그인·약품 검색 화면 |

---

## 9. 하루 끝 점검 (15분)

1. 끝난 것
2. 막힌 것 (막힌 사람을 누가 도울지)
3. 다음에 할 것
4. 바꿔야 할 이름·모양이 있는지 → 있으면 여기서만 합의하고 `docs/`부터 고침

---

## 10. 이 계획으로 바뀐 결정

`02_decisions.md` D-20 ~ D-24에 적었고, `01_overview.md` 5·10·12·14장에 반영했어요.

| 번호 | 내용 |
|---|---|
| D-20 | 평가는 가볍게 (금기 쌍 20, 오타 20, 검색 질문 20) |
| D-21 | Rerank 비교 실험은 하지 않음 |
| D-22 | RAGAS 답변 충실도·질문 분류 평가는 하지 않음 |
| D-23 | 역할 🅰🅱🅲 + 파일 주인 |
| D-24 | 문서는 🅰가 공용 뼈대 단계에서 올림 (바뀜 → D-26) |

## 11. 아직 정하지 않은 것

| 남은 것 | 관련 |
|---|---|
| 발표용 비교 실험 "LLM 단독 판정 vs DB 판정"을 할지 (평가를 가볍게 하면서 아직 안 정함) | `01_overview.md` 10장 |
| 데모 약 30개 목록 (🅱가 2번 동안 초안) | 3장 |
| 평가용 금기 쌍 20개를 어디서 고를지 ("병용금기약물 AI 학습용 파일"을 받을지, DB의 `dur_rules`에서 고를지) | 7장 |
| `frontend/` 공용 파일(`App.jsx`, `api/`, `components/` 등)의 주인 | 5장 |
