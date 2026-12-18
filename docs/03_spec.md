# 03. 세부 명세 (spec)

- 프로젝트: 복약 도우미
- 처음 만든 날: 2026-12-14 (D1)
- 상태: **초안** (팀 확인 전). 1장의 "이 문서에서 새로 제안한 것"을 확인받으면 확정이에요.
- 수정 01 (2026-12-14): 수정본 `03_spec_01.md`의 내용(약 이름 찾기, 에이전트 처리 순서)을 이 문서에 합쳤어요. 바뀐 곳은 아래 표와 본문의 **[수정 01]** 표시를 보면 돼요.

| 바뀐 곳 | 내용 |
|---|---|
| 1장 | S-09 ~ S-13 추가 |
| 4-1 | 원래 이름 그대로 먼저 비교(0단계), DB 이름도 메모리에서 같은 규칙으로 정규화, 앞부분 일치·rapidfuzz는 **항상 `candidates`**. 별칭 규칙: 제품이 하나뿐인 다른 이름만 넣고 `exact`, 오타는 넣지 않음 (S-12) |
| 6 | `search_logs.verdict`: 설명·추가 질문도 `NULL` |
| 9-1 | `system_prompt`는 `make_prompt()`로 올해 연도를 넣어 만듦 |
| 9-2 | `MedAnswer.verdict`에 `"설명"`(설명만 한 답), `"추가 질문"`(드실 분 나이를 되물음) 추가 |
| 9-3 | **DB만 조회**(외부 사이트·자기 지식 금지), **누구의 약인지 판단**(다른 사람이면 [내 정보] 안 씀, S-13), 질문 종류 먼저 판단, 오타 보정 시 항상 확인, 후보 고른 뒤 원래 질문 이어서, 설명은 `search_drug_info` 먼저 |
| 9-4 | 후보 선택 흐름 추가 (확인할 약이 여러 개면 질문 순서대로 하나씩) |
| 9-5 | 설명·후보 선택·추가 질문·범위 밖은 판정 비교 없이 금지 표현만 검사 |
| 12 | `resolve_drug` 테스트 4개, 에이전트 테스트 4개(설명 질문, 다른 사람 약 3개) 추가 |

- 수정 02 (2026-12-16): 증상으로 일반의약품 찾기(`02_decisions.md` D-28). 바뀐 곳은 아래 표와 본문의 **[수정 02]** 표시를 보면 돼요.

| 바뀐 곳 | 내용 |
|---|---|
| 2, 4 | Tool 6개: `search_by_symptom` 추가 (4-6) |
| 4-5, 8-2 | `search`에 `section` 인자 추가 (인덱스는 그대로) |
| 7-1, 9-4 | `candidates`에 `search_by_symptom` 결과도 담음 (모양은 그대로) |
| 9-1, 9-3 | 질문 종류에 "증상으로 약 찾기" 추가, 범위 밖에서 "무슨 약?" 뺌, 범위 밖 안내 문구 |
| 12 | 에이전트·`search_by_symptom` 테스트 추가 |
| 2, 4, 5 | 판정 파일 이름을 코드에 맞춤: `services/judge.py` → `services/judge_service.py`, 판정 함수는 `db` 인자를 받음 |

- 수정 03 (2026-12-17): 에이전트 답을 Tool 결과로 바로잡기(`02_decisions.md` D-32). 바뀐 곳은 아래 표와 본문의 **[수정 03]** 표시를 보면 돼요.

| 바뀐 곳 | 내용 |
|---|---|
| 2 | `tests/test_agent.py`, `eval/agent_eval.py` 추가 |
| 9-1 | 미들웨어 `stop_repeat` 추가, 반복 한도 50단계 |
| 9-3 | 처리 순서 0번(나이 먼저), 약 이름은 그대로 넘기기, `symptom`은 증상 단어만 |
| 9-4 | Tool 결과로 답을 바로잡는 규칙 (후보 · 증상 · 나이 · 판정 단계) |
| 9-5 | 금지 표현에 "안전한" 추가 |
| 12 | 에이전트 단위 테스트 · 평가 추가 |

- 이 문서의 자리: **코드를 쓸 때 보는 문서**예요. Tool·함수의 입출력, 판정 JSON, 판정 규칙과 문구, 쓰는 DB 칸, API 주소, 폴더 구조를 정해요. 왜 그렇게 정했는지는 `02_decisions.md`에 있어요.
- 규칙: 여기 적힌 이름과 모양은 **세 명이 합의하지 않으면 바꾸지 않아요.** 바꿀 때는 `02_decisions.md`에 먼저 적어요.

---

## 1. 이 문서에서 새로 제안한 것 (팀 확인 필요)

`02_decisions.md`에 없던 세부를 정하느라 새로 제안한 것이에요. 확인받으면 `02_decisions.md`에 다음 빈 번호부터 옮겨 적어요 (S-07은 D-31로 옮김).

| 번호 | 제안 | 이유 |
|---|---|---|
| S-01 | 지병·상호작용 "주의"는 RAG가 아니라 **`check_dur` 안에서 글자 검색**으로 찾는다 (5-4) | 판정은 같은 입력에 항상 같은 결과여야 해요(설계 원칙 1). 주의사항 글에서 단어를 찾는 건 코드로 정확히 할 수 있어요. RAG(`search_drug_info`)는 설명에만 써요 |
| S-02 | 노인주의·투여기간주의는 **주의(노랑)** (5-3) | DUR 이름부터 "주의"이고, 금지가 아니라 조심해서 쓰라는 규칙이에요 |
| S-03 | 출생연도만 알 때 나이는 **두 가지(올해 − 출생연도, 그 − 1)를 다 따져서 하나라도 걸리면 해당** (5-3) | 생일을 몰라서 만 나이가 1살 차이 날 수 있어요. "놓치지 않기" 쪽으로 해요 |
| S-04 | 이름에 "수출"이 들어간 품목은 **약 이름 후보에서 뺀다** (4-1) | 수출용 품목이 3,942개예요. "판콜에이"를 치면 수출용까지 후보로 나와요 |
| S-05 | 판정 JSON 모양을 뼈대 코드에서 **네 군데 바꾼다** (3장) | 출생연도(D-16), 임부 등급(D-08), 어느 약끼리인지 표시, 투여기간주의 |
| S-06 | `check_daily_dose`는 약마다 복용량을 받는다 (`doses` 목록) (4-3) | ROLES.pdf는 복용량 하나만 받는데, 약이 두 개면 복용량도 두 개예요 |
| S-07 | 로그인은 **수업 FastAPI 9장의 JWT** 방식 (7장) → **D-31로 확정** | 뼈대 코드는 주소에 `username`을 그냥 넣어서 남의 이름으로도 요청할 수 있어요. 수업에서 배운 방식이에요 |
| S-08 | `search_logs`에는 입력 위치(채팅/검색)를 이번엔 남기지 않는다 (6장) | 표에 칸이 없어요. 공용 DB 구조를 바꾸면 `run_all.bat`을 다시 돌릴 때 사라져요 |
| S-09 **[수정 01]** | 약 이름은 정규화하기 전에 **원래 이름 그대로 `item_name`과 먼저 비교**한다 (4-1 0단계) | 괄호를 지우면 서로 다른 약 34개 이름이 같아져요(예: 대한포도당주사액 5% / 10% / 20%). 후보 버튼은 정식 이름을 보내므로 원래 이름으로 비교해야 한 번에 정해져요. 수출용을 뺀 31,237개 중 이름이 완전히 같은 건 3쌍뿐이에요 |
| S-10 **[수정 01]** | 오타 보정(앞부분 일치·rapidfuzz)으로 찾은 약은 **후보가 하나여도, 점수가 높아도 항상 `candidates`**로 돌려주고 사용자에게 확인받는다 (4-1, 9-3) | 판정은 정확도가 가장 중요해요. 보정된 이름으로 바로 판정하면 다른 약을 판정할 수 있어요. 확인은 "후보 선택" 답변 + 채팅 화면의 후보 버튼으로 해요(휴먼 인 더 루프 미들웨어는 쓰지 않음) |
| S-11 **[수정 01]** | 에이전트는 **질문 종류(판정 / 설명 / 둘 다 / 범위 밖)를 먼저 판단**하고, 설명은 `search_drug_info`를 먼저 부른 뒤 결과가 없거나 처방약이면 `get_permit_text`를 부른다 (9-3) | 설명만 묻는 질문은 `check_dur`를 부르지 않아 `has_easy`를 알 수 없었어요 |
| S-12 **[수정 01]** | 별칭(`aliases.csv`)에는 **제품이 하나뿐인 다른 이름**(줄임말·용량 표기·영어)만 넣고 `exact`로 바로 확정한다. **오타는 넣지 않는다** (4-1 별칭 규칙) | 오타를 별칭으로 특정 제품에 묶으면 다른 약으로 판정할 수 있어요(예: "타이레널"은 타이레놀 4종 중 어느 것인지 모름). 오타는 rapidfuzz 후보로 항상 확인받고(S-10), 별칭은 팀이 확인한 이름이라 묻지 않아요 |
| S-13 **[수정 01]** | 에이전트는 **누구의 약인지 질문마다 판단**해서, 다른 사람 약이면 `[내 정보]`를 쓰지 않고 질문에 나온 정보만 넘긴다. 나이를 모르면 판정 전에 먼저 묻는다(`verdict = "추가 질문"`). 또 프롬프트에 "DB만 Tool로 조회, 외부 사이트·자기 지식 금지"를 명시한다 (9-3) | 임신 중인 엄마가 아기 약을 물으면 임부금기가 잘못 걸리고 소아 연령 금기는 놓쳐요. 화면에서 대상을 고르는 방식(B)이나 HITL 승인 방식보다 작업이 적어 프롬프트 판단(A)으로 정했어요. "공공 데이터로 확인"이라고만 쓰면 모델이 자기 지식을 공식 자료처럼 말할 수 있어요 |

---

## 2. 폴더와 파일

ROLES.pdf의 구조에서 영양제 파일을 뺐어요. 담당자는 `04_plan.md`에서 정해요.

```
medhelper/
├─ main.py, core/, database/        공용 (바꿀 때 3명 합의)
├─ schemas/                          공용 (chat_schema.py = 판정 JSON)
├─ models/
│  ├─ drug_model.py                  products 등 의약품 6개 테이블 ORM
│  └─ user_model.py                  users, search_logs ORM
├─ rag/
│  ├─ embed_easy.py                  e약은요 임베딩 → FAISS 저장, embedded_at 기록
│  └─ retriever.py                   search(): 하이브리드 + Rerank
├─ tools/
│  ├─ drug_tools.py                  find_drug, check_dur, check_daily_dose, get_permit_text
│  └─ search_tools.py                search_drug_info, search_by_symptom
├─ agents/
│  ├─ agent.py                       create_agent, read_tool_results() (Tool 결과에서 판정·후보 꺼내기)
│  └─ prompts.py                     SYSTEM_PROMPT, MedAnswer
├─ services/
│  ├─ name_resolver.py               resolve_drug()
│  ├─ judge_service.py               판정 로직 (check_dur·check_daily_dose가 부름) [수정 02]
│  ├─ verify.py                      verify()
│  └─ chat·drug·auth·profile_service.py   chat_service.py = chat() (/chat 처리 순서 9-4)
├─ routes/                           chat·drug·auth·profile_route.py
├─ frontend/src/pages/               ChatPage.jsx(채팅), SearchPage.jsx(약품 검색), LoginPage.jsx(로그인·내 정보) (React + Vite, D-25)
├─ data/
│  ├─ query_mapping.yaml             질문 유형 8종 → 데이터 경로
│  ├─ aliases.csv                    약 별칭 (예: 까스활명수 → 198900667)
│  ├─ condition_keywords.yaml        지병 → 찾을 단어 (5-4)
│  └─ faiss_easy/                    FAISS 인덱스 (git에 안 올림)
├─ tests/                            test_judge.py, test_resolver.py, test_retriever.py, test_agent.py [수정 03]
└─ eval/                             평가셋, 평가 스크립트, agent_eval.py (에이전트 Tool 호출 평가) [수정 03]
```

- `.gitignore`에 `data/faiss_easy/`를 더해요.
- `services/judge_service.py`는 ROLES.pdf에 없던 파일이에요. Tool(`@tool`)은 LLM용 겉모양이고, 판정 계산은 여기 두면 **LLM 없이 테스트**할 수 있어요.

---

## 3. 판정 JSON (`schemas/chat_schema.py`)

화면의 판정 카드는 이 JSON을 **LLM을 거치지 않고** 바로 그려요.

### 3-1. 모양

```python
class JudgeDrug(BaseModel):
    item_seq: str
    item_name: str
    otc_type: str | None          # "일반의약품" / "전문의약품"
    has_easy: bool = False        # ★ 더함: 처방약 안내 문구를 띄울지

class Finding(BaseModel):
    type: Literal[
        "combination",            # 병용금기
        "duplicate_ingredient",   # 같은 성분 중복
        "efficacy_duplicate",     # 효능군 중복
        "pregnancy",              # 임부금기
        "age",                    # 특정연령대금기
        "elderly",                # 노인주의
        "duration",               # ★ 더함: 투여기간주의
        "daily_max",              # 하루 최대량 초과
        "interaction_text",       # 글에 상대 약 성분이 나옴
        "condition_text",         # 글에 내 지병이 나옴
    ]
    level: Literal["confirmed", "caution"]   # ★ 더함: 이 근거 하나의 단계
    item_seqs: list[str]          # ★ 더함: 어느 약(들)에 대한 근거인지
    ingredient: str | None = None
    grade: str | None = None      # ★ 더함: 임부금기 "1등급" / "2등급"
    source: str                   # 예: "DUR 병용금기", "e약은요 주의사항", "허가정보 주의사항"
    detail: str                   # 5-6 문구
    quote: str | None = None      # 글 검색 근거일 때 인용문
    chunk_id: str | None = None   # 글 근거일 때 "item_seq:section"

class ProfileApplied(BaseModel):
    pregnant: bool = False
    conditions: list[str] = []
    birth_year: int | None = None # ★ 바꿈: age_group → birth_year (D-16)

class Judgement(BaseModel):
    level: Literal["confirmed", "caution", "unknown"]
    title: str                    # 5-6 제목
    drugs: list[JudgeDrug] = []
    findings: list[Finding] = []
    profile_applied: ProfileApplied = ProfileApplied()
    notices: list[str] = []       # ★ 더함: 처방약 안내, "나이 정보 없음" 같은 고정 안내
    supplement_warnings: list[str] = []   # 확장용. 이번에는 항상 빈 목록
    data_as_of: str               # .env의 DATA_AS_OF (2026-12-13)
```

★ = 뼈대 코드(첫 커밋)에서 바뀌는 곳이에요(S-05).

### 3-2. 단계 정하는 규칙

1. `findings` 중 하나라도 `level == "confirmed"`이면 → `confirmed`
2. 아니고 하나라도 `caution`이면 → `caution`
3. `findings`가 비었으면 → `unknown`

### 3-3. 예시 (판콜에이내복액 + 타이레놀정500, 임신 중 아님, 고혈압)

```json
{
  "level": "confirmed",
  "title": "함께 복용하지 마세요",
  "drugs": [
    {"item_seq": "196800036", "item_name": "판콜에이내복액", "otc_type": "일반의약품", "has_easy": true},
    {"item_seq": "202106092", "item_name": "타이레놀정500밀리그람(아세트아미노펜)", "otc_type": "일반의약품", "has_easy": true}
  ],
  "findings": [
    {"type": "duplicate_ingredient", "level": "confirmed", "item_seqs": ["196800036", "202106092"],
     "ingredient": "아세트아미노펜", "source": "허가정보 성분",
     "detail": "두 약 모두 아세트아미노펜이 들어 있어요. 같은 성분을 겹쳐 먹게 돼요."},
    {"type": "condition_text", "level": "caution", "item_seqs": ["196800036"],
     "source": "e약은요 주의사항",
     "detail": "판콜에이내복액 주의사항에 '고혈압'이 나와요.",
     "quote": "…갑상선질환, 당뇨병, 고혈압, 위십이지장궤양…", "chunk_id": "196800036:atpn"}
  ],
  "profile_applied": {"pregnant": false, "conditions": ["고혈압"], "birth_year": null},
  "notices": ["나이 정보가 없어 연령 금기는 확인하지 않았어요."],
  "supplement_warnings": [],
  "data_as_of": "2026-12-13"
}
```

---

## 4. 함수와 Tool

에이전트에 넣는 Tool은 6개예요 **[수정 02]**. Tool은 결과를 **문장이 아니라 JSON 문자열**로 돌려줘요(`search_drug_info`만 근거 목록 문자열).

| Tool | 감싸는 함수 | 파일 |
|---|---|---|
| `find_drug` | `resolve_drug` | `tools/drug_tools.py` → `services/name_resolver.py` |
| `check_dur` | `judge.check_dur` | `tools/drug_tools.py` → `services/judge_service.py` |
| `check_daily_dose` | `judge.check_daily_dose` | `tools/drug_tools.py` → `services/judge_service.py` |
| `get_permit_text` | (DB 조회) | `tools/drug_tools.py` |
| `search_drug_info` | `search` | `tools/search_tools.py` → `rag/retriever.py` |
| `search_by_symptom` **[수정 02]** | `retriever.search` + `judge.check_dur` | `tools/search_tools.py` → `rag/retriever.py`, `services/judge_service.py` |

- 판정 함수 **[수정 02]**: `from services import judge_service as judge`로 불러와요(`drug_tools.py`와 같음). DB 세션을 마지막 인자로 받아요.
  - `judge.check_dur(item_seqs, pregnant, birth_year, conditions, db) -> dict` — `Judgement` 모양(3장). `birth_year`는 `None`일 수 있어요(출생연도 모름).
  - `judge.check_daily_dose(doses, db) -> dict`
  - 세션은 Tool에서 `with SessionLocal() as db:`로 열어 넘겨요.

### 4-1. `resolve_drug(text) -> dict` / `find_drug(name: str) -> str`

**출력**
```json
{"status": "exact" | "candidates" | "fail",
 "item_seq": "202106092",            // exact일 때만
 "item_name": "타이레놀정500밀리그람(아세트아미노펜)",
 "candidates": [{"item_seq": "...", "item_name": "...", "score": 87.5}]}   // 최대 3개
```

**`status` 값의 뜻**

| 값 | 뜻 | 에이전트 |
|---|---|---|
| `exact` | 입력한 이름이 품목 하나와 **그대로** 맞음 (보정 없음) | 바로 판정·설명 |
| `candidates` | 그대로 맞지는 않아 **비슷한 후보**를 찾음. 후보가 1개여도 해당 | "혹시 ○○이 맞나요?" / "어떤 약인가요?" + 후보 버튼 |
| `fail` | 비슷한 약도 없음 | 이름을 다시 알려 달라고 함 |

**순서 [수정 01]** — 위에서부터 먼저 맞는 것

0. **원래 이름 그대로**: 입력(앞뒤 공백만 제거)이 `products.item_name`과 **정확히 같은 품목이 1개** → `exact` (S-09)
   - 후보 버튼은 정식 이름을 보내므로 여기서 바로 정해져요.
   - 같은 이름이 2개 이상(3쌍 있음)이면 → 그 품목들로 `candidates`
1. **정규화**: 앞뒤 공백·가운데 공백 제거, 소문자, 용량 표기 통일(`mg`·`밀리그람`·`밀리그램` → `밀리그램`), 괄호와 괄호 안 글자 제거
   - 예: `타이레놀정500밀리그람(아세트아미노펜)` → `타이레놀정500밀리그램`
2. `aliases.csv`에 있으면 → 그 `item_seq`로 `exact` (확인 없이 바로 확정, 아래 "별칭 규칙")
3. 정규화한 입력이 **정규화한 DB 이름**과 정확히 같은 것이 1개 → `exact` / 2개 이상 → `candidates`
4. 정규화한 DB 이름이 입력으로 **시작하는** 품목이 있으면 → 상위 3개 `candidates` (**1개여도** `candidates`, S-10) (예: "타이레놀" → 3개)
5. rapidfuzz 점수(초깃값, 평가 후 조정): 70점 이상 → 상위 3개 `candidates` (**90점 이상 1개여도** `candidates`, S-10) / 70점 미만 → `fail`
6. 이름에 "수출"이 들어간 품목은 후보에서 뺌 (S-04)
7. **조사 떼고 다시 찾기**: 0 ~ 5단계 결과가 `exact`가 아니면, 이름 끝의 조사(이랑 · 하고 · 이나 · 이요 · 에요 · 랑 · 이 · 가 · 은 · 는 · 을 · 를 · 와 · 과 · 도 · 요)를 뗀 이름으로 다시 찾아요. 떼는 방법이 여럿이면(판콜에이랑 → 판콜에 / 판콜에이) `exact`가 나오는 쪽을 쓰고, 처음 결과가 `fail`이면 `fail`이 아닌 결과를 써요. LLM이 "타이래놀이랑"을 "타이래놀이"로 넘기는 경우 때문이에요. 처음부터 떼지 않는 건 "판콜에이"처럼 이름이 조사로 끝나는 약 때문이에요

**DB 이름 비교 방법 [수정 01]**
- `products.name_normalized` 칸은 이름과 달리 괄호와 `밀리그람`이 **그대로 남아 있어요**(예: `타이레놀정500밀리그람(아세트아미노펜)`). 그래서 SQL로 `name_normalized = '타이레놀정500밀리그램'`을 하면 **0건**이에요.
- 서버를 켤 때 품목 이름 목록(수출 제외 31,237개)을 메모리에 올리고, **DB 이름에도 1번과 같은 정규화를 적용**해 둔 뒤 3·4번을 메모리에서 비교해요.
- 0번은 SQL `item_name = :입력`으로 해도 돼요.

**별칭 규칙 (`data/aliases.csv`) [수정 01]** (S-12)
- 별칭은 **"제품이 하나뿐인 다른 이름"**만 넣어요. 팀이 직접 확인해서 넣은 것이라 보정이 아니므로 `exact`로 바로 확정해요.
- **오타는 별칭에 넣지 않아요.** 오타는 rapidfuzz가 후보로 찾고, S-10대로 항상 확인받아요.
- **같은 이름의 제품이 여러 개면 별칭으로 만들지 않아요.** 팀이 하나를 대신 고르는 셈이라, 후보 버튼으로 사용자가 직접 골라야 해요.

| 넣는 것 | 예 | 연결할 품목 |
|---|---|---|
| 줄임말 | 까스활명수 | 까스활명수큐액 (198900667) |
| 줄임말 | 판콜에이 | 판콜에이내복액 (196800036) |
| 용량만 붙인 이름 | 타이레놀500 | 타이레놀정500밀리그람(아세트아미노펜) (202106092) |
| 용량만 붙인 이름 | 부루펜400 | 부루펜정400밀리그램(이부프로펜) (198300343) |
| 영어 이름 | tylenol500 | 타이레놀정500밀리그람(아세트아미노펜) (202106092) |

| 넣지 않는 것 | 예 | 이유 |
|---|---|---|
| 오타 | 타이레널, 가스활명수, 게비스콘 | rapidfuzz 후보 → 항상 확인 |
| 제품이 여러 개인 이름 | 타이레놀(4개), 게보린(3개), 개비스콘(2개), 판피린(11개) | 사용자가 직접 골라야 함 |
| 정식 이름이 이미 있는 이름 | 활명수(195700020, 까스활명수큐액과 다른 제품), 코푸시럽(196900130, 전문의약품) | 4-1 0단계(원래 이름 비교)에서 그 품목으로 바로 `exact`가 돼요. 별칭으로 만들면 가려지거나 다른 제품을 가리켜요 |

- 별칭 왼쪽 칸(사람이 쓰는 이름)도 1번과 같은 규칙으로 정규화해서 비교해요(`tylenol 500` = `tylenol500`).
- 파일 모양: `alias,item_seq` 두 칸 (예: `까스활명수,198900667`)

- 결과는 `search_logs`에 기록해요(6장).

### 4-2. `check_dur(item_seqs, pregnant=False, birth_year=None, conditions=[]) -> str`

**입력**
| 이름 | 모양 | 예 |
|---|---|---|
| `item_seqs` | `list[str]`, 1개 이상 | `["196800036", "202106092"]` |
| `pregnant` | `bool` | `true` |
| `birth_year` | `int \| None` | `1958` |
| `conditions` | `list[str]` (지병 8종 중) | `["고혈압"]` |

- 본인 약이면 메시지 첫 줄 `[내 정보: …]`에서 값을 읽어 넘겨요(D-15). 다른 사람 약이면 질문에 나온 정보만 넘기고(없으면 `pregnant=false`, `conditions=[]`), 나이를 모르면 부르지 않고 먼저 물어요(S-13, 9-3 1-1).
- **출력**: `Judgement` JSON 문자열 (3장). 판정 규칙은 5장.
- 약이 1개면 병용금기·중복은 건너뛰고 약 하나의 DUR만 봐요.

### 4-3. `check_daily_dose(doses) -> str`

**입력**
```json
{"doses": [{"item_seq": "196800036", "per_dose": 1, "times_per_day": 3},
           {"item_seq": "202106092", "per_dose": 2, "times_per_day": 3}]}
```
- `per_dose`: 1회에 먹는 개수(정·캡슐·병·포). `times_per_day`: 하루 횟수.
- 사용자가 개수를 말하지 않으면 에이전트는 이 Tool을 부르지 않고 최대량만 안내해요(D-07 규칙 4).

**출력**
```json
{"findings": [ /* daily_max Finding, 초과일 때만 */ ],
 "results": [{"ingredient": "아세트아미노펜", "total_mg": 3900, "max_mg": 4000,
              "exceeded": false, "basis": "DUR 용량주의"}],
 "notices": ["구아이페네신: 함량 정보가 없어 계산하지 못했어요."]}
```
- `chat_service`가 이 `findings`를 `check_dur`의 Judgement에 합치고, 3-2 규칙으로 단계를 다시 정해요.
- 계산 규칙은 5-5.

### 4-4. `get_permit_text(item_seq, section) -> str`

- `section`: `"efcy"`(효능) / `"use_method"`(용법) / `"atpn"`(주의사항, 일반의약품만)
- `drug_texts`에서 `source='permit'`인 본문을 돌려줘요. 없으면 `"허가 원문에 이 항목이 없어요."`
- e약은요가 없는 약(`has_easy=0`)의 설명에 써요.

### 4-5. `search(query, item_seq=None, section=None, k=5) -> list[dict]` / `search_drug_info(query, item_seq=None) -> str`

- `section` **[수정 02]**: 넣으면 그 섹션 문서만 남겨요(8-2 4번). `search_drug_info`는 넣지 않고, `search_by_symptom`이 `"efcy"`로 써요.

**`search` 출력**
```json
[{"chunk_id": "202106092:use_method", "item_seq": "202106092", "item_name": "타이레놀정500밀리그람(아세트아미노펜)",
  "section": "use_method", "score": 0.83, "text": "[타이레놀정500…] 사용법: …"}]
```

**`search_drug_info` 출력**
```
[근거1] (0.83) 타이레놀정500밀리그람(아세트아미노펜) · 사용법: 만 12세 이상 및 성인은 …
[근거2] (0.71) …
```
- 근거가 없으면 `"관련 설명을 찾지 못했어요."`
- 검색 방식은 8장.

### 4-6. `search_by_symptom(symptom, pregnant=False, birth_year=None, conditions=[]) -> str` [수정 02]

증상으로 일반의약품을 찾고, 내 정보로 걸러서 후보 3개까지 돌려줘요 (D-28).

**입력**
| 이름 | 모양 | 예 |
|---|---|---|
| `symptom` | `str` | `"열"`, `"속쓰림"` |
| `pregnant`, `birth_year`, `conditions` | `check_dur`와 같음 (4-2) | 약을 먹을 사람 기준. 다른 사람이면 S-13 규칙 그대로 |

**처리**
1. `retriever.search(f"{symptom}에 사용합니다", section="efcy", k=10)`로 효능 글에서 약을 찾아요. e약은요만 임베딩했으므로 결과는 모두 일반의약품이에요.
   - 질문을 효능 글 문장 모양으로 바꾸면 Rerank 1위 점수가 약 5배예요 (D-30). 그래서 `symptom`에는 증상 단어만 넣어요.
2. 같은 `item_seq`는 하나만 남겨요.
3. 세션 하나(`with SessionLocal() as db:`)로 약마다 `judge.check_dur([item_seq], pregnant, birth_year, conditions, db)`를 따로 불러요. 여러 약을 한 번에 넣으면 찾은 약끼리 병용 판정이 섞여요.
4. `level`이 `confirmed`인 약은 빼고, 나머지는 `level`, `title`과 함께 검색 점수 순서로 3개까지 남겨요. 임부금기는 1·2등급 모두 `confirmed`(D-08)라서 임신 중이면 빠져요.

**출력** — `find_drug`의 `candidates`와 같은 모양이라 후보 버튼을 그대로 써요
```json
{
  "status": "candidates",
  "candidates": [
    {"item_seq": "202106092", "item_name": "타이레놀정500밀리그람(아세트아미노펜)", "score": 0.81,
     "level": "unknown", "title": "공식 데이터에서 확인되지 않았어요 (안전하다는 뜻은 아니에요)"},
    {"item_seq": "196800036", "item_name": "판콜에이내복액", "score": 0.74,
     "level": "caution", "title": "복용 전 약사와 상담하세요"}
  ],
  "excluded": 1,
  "notices": ["내 정보 기준으로 확정 판정이 나온 약 1개는 뺐어요."]
}
```
- `level`, `title`은 `check_dur` 결과 그대로예요. `Candidate`에 없는 칸이라 화면에는 안 나가고, 에이전트가 답변 글에 주의 표시를 할 때만 써요.
- 남은 약이 없으면 `status`를 `"none"`, `candidates`를 빈 목록으로 돌려줘요. `notices`: 검색 결과가 없으면 `"이 증상으로 찾은 일반의약품이 없어요."`, 모두 뺐으면 `"내 정보 기준으로 확인된 약이 없어요."`

---

## 5. 판정 규칙 (`services/judge_service.py`)

### 5-1. 쓰는 DB 칸

| 테이블 | 칸 | 쓰는 곳 |
|---|---|---|
| `products` | `item_seq`, `item_name`, `name_normalized`, `otc_type`, `form_code`, `has_easy` | 이름 찾기, 약 정보, 처방약 안내 |
| `product_ingredients` | `item_seq`, `mtral_code`, `mtral_nm`, `qnt`, `unit` | 같은 성분 중복, 하루 최대량 |
| `product_dur` | `item_seq`, `type_name`, `dur_code`, `mix_type`, `mix_key` | DUR 7종 연결 |
| `dur_rules` | `type_name`, `dur_code`, `mix_type`, `mix_key`, `ingr_name`, `partner_dur_code`, `partner_ingr_name`, `grade`, `age_limit`, `age_unit`, `age_cmp`, `age_base`, `max_qty`, `max_qty_unit`, `max_days`, `effect_name`, `content` | 판정 근거 |
| `day_max_dose` | `mtral_code`, `form_code`, `max_qty`, `unit` | 하루 최대량 (개수 기준) |
| `drug_texts` | `item_seq`, `source`, `section`, `body` | 지병·상호작용 글 검색, 설명 |

조인 방법은 `medhelper_db_setup/README.txt` 5번과 `example_queries.sql`을 따라요.

### 5-2. 확정(빨강) 규칙

| type | 언제 | 쿼리 근거 |
|---|---|---|
| `combination` | 두 약의 병용금기 D코드 쌍이 `dur_rules`의 (`dur_code`, `partner_dur_code`) 또는 그 반대 | example 2번 |
| `duplicate_ingredient` | 두 약의 `product_ingredients.mtral_code`가 같음 (D-06) | — |
| `efficacy_duplicate` | 두 약의 효능군중복 규칙 `effect_name`이 같음 (D-06) | example 4번 |
| `pregnancy` | `pregnant == true`이고 약에 임부금기가 걸림. 1·2등급 모두 (D-08) | example 3번 |
| `age` | 특정연령대금기 조건에 나이가 맞음 (5-3) | example 3번 |
| `daily_max` | 하루 합계가 최대량을 넘음 (5-5) | example 5·5-1번 |

### 5-3. 주의(노랑) 규칙

| type | 언제 |
|---|---|
| `elderly` | 65세 이상이고 노인주의가 걸림 (S-02) |
| `duration` | 투여기간주의가 걸림. `max_days`를 안내 (S-02) |
| `interaction_text` | 한 약의 글에 다른 약의 성분 이름이 나옴 (5-4) |
| `condition_text` | 약의 글에 내 지병 단어가 나옴 (5-4) |

**나이 계산 (S-03)**
- 출생연도만 알아서 나이를 `올해 − 출생연도`와 `올해 − 출생연도 − 1` 두 개로 봐요. **둘 중 하나라도** 조건(`age_cmp`: 이하·미만·이상·초과, `age_limit`)에 맞으면 해당이에요.
- `age_unit`이 `개월`·`주`이면 나이가 0 ~ 1세일 때만 해당으로 봐요(나이 1세 = 12개월로 계산).
- 출생연도가 없으면 `age`·`elderly`는 건너뛰고 `notices`에 "나이 정보가 없어 연령 금기는 확인하지 않았어요."를 넣어요.

### 5-4. 글자 검색 규칙 (S-01)

**찾는 글**
- e약은요가 있으면(`has_easy=1`): `source='easy'`의 `atpn_warn`, `atpn`, `intrc`
- 없으면: `source='permit'`의 `atpn` (일반의약품만 있어요)
- 전문의약품은 찾을 글이 없어요 → `notices`에 처방약 안내 (D-05)

**지병 단어 (`data/condition_keywords.yaml`, 초안)**

| 지병 | 찾을 단어 |
|---|---|
| 고혈압 | 고혈압 |
| 당뇨 | 당뇨 |
| 간질환 | 간장질환, 간질환, 간장애, 간기능 |
| 신장질환 | 신장질환, 신장애, 신부전, 콩팥 |
| 위장질환 | 위장, 위궤양, 십이지장궤양, 소화성궤양 |
| 천식 | 천식 |
| 심장질환 | 심장질환, 심장애, 심부전, 협심증, 부정맥 |
| 갑상선질환 | 갑상선 |

**상대 약 성분**
- 다른 약의 `mtral_nm`을 그대로 찾고, 끝에 붙은 염 이름(아르기닌, 염산염, 나트륨, 칼륨, 칼슘, 마그네슘, 말레산염, 시트르산염, 무수물, 수화물)을 뗀 이름으로도 찾아요.
- 글에서 흔히 쓰는 이름도 같이 찾아요: 아세틸살리실산 → 아스피린, 아세트아미노펜 → 파라세타몰.
- 2글자 미만 이름은 찾지 않아요.

**인용**
- 단어가 들어 있는 문장(마침표나 줄바꿈 사이) 하나를 `quote`에 넣어요. 한 약·한 단어에 인용은 하나만이에요.

### 5-5. 하루 최대량 계산 (D-07)

1. 약마다 성분 mg = `qnt` × 단위 환산(`그램` × 1000, `마이크로그램` ÷ 1000, `밀리그램` 그대로). 다른 단위(밀리리터, 아이.유 등)는 계산하지 않아요.
2. 성분별 하루 합계 = Σ(약의 성분 mg × `per_dose` × `times_per_day`)
3. 그 성분의 용량주의 규칙(`dur_rules`, `mix_type='단일'`, `max_qty`가 있음)과 비교해요. `max_qty_unit`도 같은 방식으로 환산해요.
4. 용량주의 기준이 없거나 함량이 비었으면, 약 하나 기준으로 `day_max_dose`(`mtral_code` + `form_code`)의 개수와 `per_dose × times_per_day`를 비교해요.
5. 최대량이 0이거나 빈 값이면 판정하지 않고 `notices`에 넣어요.

### 5-6. 판정 문구 (초안, 팀 확인 전)

**제목 (`title`)** — 위에서부터 먼저 맞는 것

| 조건 | 제목 |
|---|---|
| `combination`·`duplicate_ingredient`·`efficacy_duplicate` 중 하나 | 함께 복용하지 마세요 |
| `daily_max` | 하루 최대량을 넘어요 |
| `pregnancy` 1등급 또는 `age` | 복용하지 마세요 |
| `pregnancy` 2등급만 | 의사 판단 없이 복용하지 마세요 |
| 단계가 `caution` | 복용 전 약사와 상담하세요 |
| 단계가 `unknown` | 공식 데이터에서 확인되지 않았어요 (안전하다는 뜻은 아니에요) |

**근거 문구 (`detail`)** — `{ }`는 DB 값

| type | 문구 |
|---|---|
| `combination` | {성분A}와 {성분B}는 함께 복용하면 안 돼요 (DUR 병용금기). 사유: {content} |
| `duplicate_ingredient` | 두 약 모두 {성분}이 들어 있어요. 같은 성분을 겹쳐 먹게 돼요. |
| `efficacy_duplicate` | 두 약 모두 {effect_name} 계열이에요 (DUR 효능군중복). |
| `pregnancy` 1등급 | 임신 중 복용하지 마세요 (임부금기 1등급). 사유: {content} |
| `pregnancy` 2등급 | 임신 중에는 의사가 필요하다고 판단할 때만 복용해요. 의사·약사와 상담하세요 (임부금기 2등급). |
| `age` | {age_base}는 복용하지 마세요 (DUR 특정연령대금기). 사유: {content} |
| `elderly` | 65세 이상은 주의가 필요한 성분이에요 (DUR 노인주의). |
| `duration` | {max_days}일을 넘겨 복용하지 않도록 주의하세요 (DUR 투여기간주의). |
| `daily_max` | {성분} 하루 합계 {total_mg}mg으로 최대 {max_mg}mg을 넘어요. |
| `interaction_text` | {약 이름} 설명에 {상대 성분}이 나와요. |
| `condition_text` | {약 이름} 주의사항에 '{지병 단어}'가 나와요. |

- `content`가 비었거나 `-`이면 "사유: …" 부분을 빼요.
- 같은 내용의 근거는 합쳐서 한 번만 넣어요(D-09).

**고정 문구**
- 처방약 안내: "처방의약품은 쉬운 설명과 지병 관련 주의 정보가 없어요. 복용 전에 의사·약사와 상담하세요."
- 답변 끝: "정확한 복약 지도는 약사 또는 의사와 상담하세요." (확정·주의·정보 없음·설명일 때만, 9-3 규칙 10)

---

## 6. DB에서 쓰는 서비스 표

| 표 | 쓰는 칸 | 안 쓰는 칸 |
|---|---|---|
| `users` | `user_id`, `login_id`, `password_hash`, `created_at` | `is_pregnant`, `birth_year`, `conditions` (D-17: 건강 정보는 세션에만) |
| `search_logs` | `user_id`, `query`(입력한 이름), `correction`(고른 약 이름), `item_seqs`, `verdict`, `latency_ms`, `created_at` | — |

- `verdict`는 `확정`·`주의`·`정보 없음`만 들어가요. 설명·후보 선택·추가 질문·범위 밖은 `NULL`이에요. **[수정 01]**
- 건강 정보(임신·지병·출생연도)는 `search_logs`에 절대 넣지 않아요.
- 입력 위치(채팅/검색)는 이번에 기록하지 않아요(S-08).
- 공용 DB 구조(`00_schema.sql`)는 바꾸지 않아요.

---

## 7. API (FastAPI)

| 메서드 | 주소 | 요청 | 응답 |
|---|---|---|---|
| POST | `/chat` | `{"message": "..."}` + 토큰 | `ChatResponse` (7-1) |
| GET | `/drugs/search?q=` | — | `{"status", "item_seq", "candidates"}` (4-1과 같은 모양) |
| GET | `/drugs/{item_seq}` | 토큰(있으면 내 정보 강조) | `DrugDetail` (7-2) |
| POST | `/auth/signup` | `{"login_id", "password"}` | `{"message"}` |
| POST | `/auth/login` | `{"login_id", "password"}` | `{"login_id", "token"}` |
| POST | `/auth/logout` | 토큰 | `{"message"}` — 세션의 건강 정보 삭제 |
| GET / PUT / DELETE | `/profile` | 토큰, PUT은 `{"pregnant", "conditions", "birth_year"}` | `Profile` |

**로그인 방식 (S-07 → D-31)**
- 수업 FastAPI 9장 방식: 비밀번호는 bcrypt(D-14), 로그인하면 JWT 발급(만료 60분), 요청 헤더 `Authorization: Bearer {token}`.
- 토큰이 없으면 `guest`로 처리해요(내 정보 없음, `thread_id = "guest"`). 헤더는 있는데 Bearer 모양이 아니거나, 토큰이 잘못됐거나 만료됐으면 401이에요.
- `/profile` PUT · DELETE는 guest면 401이에요 (guest끼리 건강 정보가 섞이지 않게). GET은 guest면 빈 `Profile`이에요. `guest`라는 아이디로는 가입할 수 없어요.
- `/drugs/{item_seq}`는 토큰이 있으면 그 사람의 내 정보로 `highlights`(임부금기 · 지병 문장)를 만들어요.
- `Profile`의 `age_group`·`save_consent`는 지워요(D-16, D-17).

### 7-1. `ChatResponse`

```python
class ChatResponse(BaseModel):
    answer: str                        # MedAnswer를 문장으로 합친 것, 또는 verify의 고정 문구
    judgement: Judgement | None        # 확정·주의·정보 없음일 때
    candidates: list[Candidate] = []   # 후보 선택일 때 (find_drug 결과), 증상으로 찾은 약 (search_by_symptom 결과) [수정 02]
    sources: list[str] = []            # 예: "식약처 DUR", "e약은요 · 사용법"
```

### 7-2. `DrugDetail`

뼈대 코드 모양에 두 가지를 더해요.
- `dur: list[Finding]` — 이 약 하나에 걸린 DUR (임부·연령·노인·용량·기간·효능군). 판정 없이 정보로만 보여 줘요.
- `highlights: list[str]` — 로그인 정보 기준 강조할 것(임신 중이면 임부금기를 맨 위로, 지병 단어가 나온 문장).

---

## 8. 검색 (RAG, `rag/`)

### 8-1. 인덱스 만들기 (`embed_easy.py`)

| 항목 | 값 |
|---|---|
| 원본 | `drug_texts`에서 `source='easy'` (27,888줄) |
| 문서 1개 | `drug_texts` 1줄 = 1문서 |
| 문서 ID (`chunk_id`) | `item_seq:section` (예: `202106092:atpn`) |
| 임베딩 입력 | `"{섹션 한글명}: {본문}"` — 약 이름을 빼서 같은 본문은 같은 벡터 |
| `page_content` | `"[{약 이름}] {섹션 한글명}: {본문}"` — BM25 검색과 LLM 전달용 |
| metadata | `chunk_id`, `item_seq`, `item_name`, `section`, `section_ko`, `content_hash` |
| 임베딩 모델 | Titan Text Embeddings V2 (`BEDROCK_EMBEDDING_ID`, 1024차원) |
| 같은 본문 | `(section, content_hash)` 쌍이 같으면 한 번만 임베딩하고 벡터를 같이 써요 (고유 본문 12,202개. `content_hash`만으로는 12,197개지만, 섹션 한글명이 임베딩 입력에 붙어서 섹션까지 같아야 같은 벡터예요) |
| 저장 | `FAISS.from_embeddings(...)` → `save_local(FAISS_PATH)` |
| 끝나면 | 전체 실행이 성공했을 때만, 벡터를 같이 쓰는 줄까지 모든 줄의 `embedded_at`을 지금 시각으로 기록 |

섹션 한글명: `efcy` 효능 / `use_method` 사용법 / `atpn_warn` 경고 / `atpn` 주의사항 / `intrc` 상호작용 / `se` 부작용 / `deposit` 보관법

**실행 방법** (저장소 루트에서 `python rag/embed_easy.py …`, 인자가 없으면 사용법만 출력)

| 인자 | 하는 일 |
|---|---|
| `--dry-run` | DB만 읽고 통계 출력 (줄 수, 고유 본문 수, 섹션별 줄 수, 입력 글자 수). Bedrock 호출 없음 |
| `--limit N` | 고유 본문 N개만 임베딩 → `data/faiss_easy/_test`에 저장. `embedded_at`은 안 바꿈 |
| `--all` | 전체 임베딩 → `FAISS_PATH`에 저장 + `embedded_at` 기록 |

- **호출 제한**: 한 번에 하나씩, 호출 사이 0.1초 쉼. 실패하면 2 · 4 · 8초 기다렸다 다시 부르고, 그래도 실패하면 멈춰요(저장 · `embedded_at` 기록 없음). 100개마다 진행 상황, 끝에 Bedrock 호출 수를 출력해요.
- **12-16 실제 실행 (`--all`)**: 12,202번 호출, 약 37분, 입력 2,858,877자, 27,888줄 `embedded_at` 기록.

### 8-2. 검색 (`retriever.py`의 `search`) — D-30

1. **BM25**: MeCab `morphs`로 자른 `BM25Retriever`, 후보 50개. 문서는 FAISS docstore에서 꺼내고(DB 안 읽음), `section`마다 한 번 만들어 캐시해요
2. **벡터**: FAISS, 후보 50개
3. **합치기**: `EnsembleRetriever(weights=[0.3, 0.7])` (BM25 : FAISS, 12-16 실험값. 평가 후 조정)
4. **필터는 검색 전에** **[수정 02, D-30]**
   - `item_seq`가 있으면: 그 약의 글(최대 7개)을 docstore에서 바로 꺼내 후보로 써요 (BM25 · FAISS 생략)
   - `section`이 있으면: 그 섹션 글만으로 만든 BM25 + FAISS `filter={"section": …}`(`fetch_k=2000`)로 찾아요
   - 후보를 뽑은 뒤에 거르면, 같은 글을 쓰는 약이 많아 결과가 0개가 될 수 있어서예요
5. **같은 글 합치기**: `content_hash`가 같은 문서는 하나만 남겨요
6. **Rerank**: `BedrockRerank.rerank()`를 직접 불러요(`cohere.rerank-v3-5:0`, 도쿄, `top_n=k`). 4 · 5번이 Ensemble과 Rerank 사이에 들어가서 `ContextualCompressionRetriever`로는 묶지 않아요
   - Rerank 질문은 사용자 질문 그대로예요. "내 정보"를 붙이는 것은 `search()` 인자에 없어서 이번에 하지 않아요
   - 점수 0.1 미만은 버려요 (12-16 실험: Cohere 정답 1위 0.15 ~ 0.65, 엉뚱한 글 0.08 ~ 0.10). 기준 때문에 0개가 되면 로그를 남겨요. 단, item_seq가 있으면 기준을 쓰지 않아요 (D-33).
7. **실패·지연**: `with_fallbacks`로, Rerank가 실패하거나 2초(`RERANK_TIMEOUT_SEC`)를 넘으면 3 ~ 5번 결과의 상위 5개를 써요. 폴백할 때 로그에 이유(오류 종류 · 메시지, 또는 시간 초과)를 남겨요.
8. **미리 준비**: `warmup()`이 FAISS 불러오기와 BM25(전체 · `efcy`) 만들기를 미리 해요. 서버 시작 때 `main.py`가 불러요 (Bedrock 호출 없음, 약 18초)

---

## 9. 에이전트 (`agents/`)

### 9-1. 설정

| 항목 | 값 |
|---|---|
| model | `core/llm.py`의 `get_llm(max_token=2048)` → Nova 2 Lite, temperature 0.0. 기본 512토큰이면 최종 답(`MedAnswer`)이 잘려 실패해요 |
| tools | 4장의 6개 **[수정 02]** |
| system_prompt | 9-3, `make_prompt()`로 올해 연도를 넣음 (회의록 에이전트의 `{today}` 방식) **[수정 01]** |
| response_format | `MedAnswer` (9-2) |
| middleware | `SummarizationMiddleware` (메시지 40개 넘으면 요약, 최근 메시지 20개 유지, D-27), `stop_repeat` (`@wrap_model_call`, 9-4 **[수정 03]**) |
| recursion_limit | 50 (`chat()`의 `config`). 넘으면 9-6 오류 안내 **[수정 03]** |
| checkpointer | `InMemorySaver`, `thread_id = login_id` (없으면 `"guest"`) |

### 9-2. `MedAnswer`

```python
class MedAnswer(BaseModel):
    verdict: Literal["확정", "주의", "정보 없음", "설명", "후보 선택", "추가 질문", "범위 밖"]   # [수정 01] "설명", "추가 질문" 추가
    findings: list[str]        # [수정 01] 첫 줄은 check_dur의 title, 다음 줄부터 근거마다 detail (문구 그대로)
    my_info_notes: list[str]   # 내 정보 관련 주의 (type이 pregnancy·age·elderly·condition_text인 근거)
    explanation: str           # 쉬운 설명, 5문장 이내
    sources: list[str]
```
- `verdict` ↔ `Judgement.level`: 확정 = `confirmed`, 주의 = `caution`, 정보 없음 = `unknown`

### 9-3. 시스템 프롬프트에 넣을 규칙 [수정 01]

- **[수정 03]** 프롬프트 처리 순서 맨 앞(0번)에 "다른 사람 약인데 나이가 없으면 어떤 Tool도 부르지 말고 먼저 묻는다"를 예시와 함께 둔다. 1살 미만은 개월 수와 상관없이 `birth_year` = 올해(개월 수를 더하거나 빼지 않음). LLM이 지키지 않아도 9-4의 코드가 막는다.

0. **DB만 조회한다** (S-13). 공공 데이터는 서비스 DB에 미리 저장한 것을 Tool로만 조회하고, 인터넷·외부 사이트는 조회할 수 없다. 모델이 알고 있는 의약품 지식으로 판정·설명하지 않는다.
1. 메시지 첫 줄 `[내 정보: …]`는 **로그인한 본인**의 정보다. 본인 약이면 `check_dur`의 `pregnant`·`birth_year`·`conditions`로 넘긴다.
1-1. **누구의 약인지 질문마다 판단한다** (S-13).

   | 대상 | 예 | `check_dur`에 넘기는 값 |
   |---|---|---|
   | 본인 | "판콜에이 먹어도 돼?" | `[내 정보]` 그대로 |
   | 다른 사람, 나이 앎 | "아버지(1950년생)가 먹어도 돼?", "75세 어머니" | 질문에 나온 정보만. `birth_year` = 1950 / 올해 − 75. `pregnant=false`, `conditions=[]` (질문에 나오면 그 값) |
   | 다른 사람, 나이 모름 | "아기한테 해열제 먹여도 돼?" | 판정 전에 `verdict = "추가 질문"`, "드실 분이 몇 살인가요?" |
   | 1살 미만 | "생후 8개월" | `birth_year` = 올해 |

   - 다른 사람 기준으로 판정했으면 `explanation` 첫 문장에 "아버지(1950년생) 기준으로 확인했어요."처럼 알려 준다.
   - 대화 중 대상이 바뀔 수 있으므로 앞 질문의 대상을 그대로 쓰지 않는다.
   - 판정 카드는 `check_dur`가 돌려준 `profile_applied`(실제로 적용한 정보)를 보여 주므로, 사용자가 잘못 적용된 걸 알아챌 수 있다.
2. **질문 종류를 먼저 판단한다** (S-11).

   | 종류 | 예 | 부르는 Tool |
   |---|---|---|
   | 판정 | "같이 먹어도 돼?", "임신 중인데 먹어도 돼?", "2정씩 하루 4번 먹어도 돼?" | `check_dur`, (개수·횟수를 말하면) `check_daily_dose` |
   | 판정 (개수 없이 최대량) | "하루에 몇 알까지 먹어도 돼?" | `check_dur` + `search_drug_info`(사용법)로 최대량 안내. `check_daily_dose`는 안 부름 (D-07 규칙 4) |
   | 설명 | "몇 시간 간격으로 먹어?", "먹고 졸려?", "어떻게 보관해?" | `search_drug_info` → (없으면) `get_permit_text` |
   | 둘 다 | "같이 먹어도 돼? 어떻게 먹어?" | 판정 먼저, 설명 붙임 |
   | 증상으로 약 찾기 **[수정 02]** | "열나는데 무슨 약 먹어?", "속쓰릴 때 먹는 약 있어?" | `search_by_symptom` → `verdict = "설명"` (규칙 13) |
   | 범위 밖 | "날씨 어때?", "무슨 병이야?", "두 배로 늘려 먹어도 돼?" | 없음 → `verdict = "범위 밖"`, 안내: "약 복용 상담만 도와드릴 수 있어요. 진단이나 용량 변경은 약사 또는 의사와 상담하세요." **[수정 02]** |

   - 몇 개씩 몇 번 먹는지 말하며 괜찮은지 묻는 건 **판정**, 정해진 용량을 늘리거나 바꿔도 되는지 조언을 구하는 건 **범위 밖**이에요.
   - 증상과 함께 약 이름을 말하면("열나는데 타이레놀 먹어도 돼?") 약 찾기가 아니라 **판정**이에요. 증상으로 무슨 병인지 묻는 건 **범위 밖**이에요. **[수정 02]**

3. 판정이든 설명이든 약 이름이 나오면 **먼저 `find_drug`**를 부른다.
   - `name`에는 사용자가 쓴 약 이름을 **글자 그대로** 넣는다. 오타처럼 보여도 고치지 않는다 **[수정 03]**.
   - `candidates`·`fail`이면 이름을 바꿔 다시 부르지 않고 사용자에게 묻는다 **[수정 03]**.
   - `exact`인 약만 쓴다.
   - `candidates`는 오타라서 비슷한 약을 찾았거나, 같은 이름의 제품이 여러 개라서 골라야 하는 경우예요.
   - `candidates`이면 **후보가 1개여도** 판정·설명하지 않고 `verdict = "후보 선택"`으로 묻는다. 1개면 "혹시 ○○이 맞나요?", 여러 개면 "어떤 약인가요?" (S-10)
   - `fail`이면 `verdict = "후보 선택"`으로 이름을 다시 묻는다.
   - 약이 여러 개일 때 하나라도 `exact`가 아니면 먼저 묻는다. 확인할 약이 여러 개면 **질문에 나온 순서대로 첫 번째 약 하나만** 먼저 묻는다.
4. 사용자가 후보 버튼으로 약 이름만 보내오면 `find_drug`로 다시 확정하고(4-1 0단계에서 `exact`), 남은 약이 있으면 다음 약을 묻고, 모두 확정되면 **이전 대화의 원래 질문을 이어서** 처리한다. 이미 확정한 약은 다시 찾지 않는다.
5. 판정 질문은 확정한 약 전체로 **`check_dur`를 한 번** 부른다. 약이 하나여도 부른다. 개수·횟수를 말했으면 `check_daily_dose`도 부르고, 말하지 않았으면 부르지 않는다.
6. 판정 문구(`title`, `detail`)는 **바꾸거나 부드럽게 하지 않고** 그대로 쓴다.
7. 설명은 **`search_drug_info`를 먼저** 부르고, 결과가 없거나 `check_dur` 결과에서 그 약의 `has_easy`가 false이면 `get_permit_text`를 부른다. 결과 문장만 근거로 쓰고, 없으면 "제공된 자료에 없어요"라고 한다 (S-11).
8. 설명만 한 답은 `verdict = "설명"`으로 한다.
9. "안전합니다", "괜찮아요" 같은 말을 하지 않는다.
10. 한국어로, 쉬운 말로, 설명은 5문장 이내. verdict가 확정·주의·정보 없음·설명이면 마지막 문장은 "정확한 복약 지도는 약사 또는 의사와 상담하세요." (후보 선택일 때는 붙이지 않음)
11. `findings` 첫 줄은 `check_dur`의 `title`, 다음 줄부터 근거마다 `detail`. `check_daily_dose`의 `findings`도 이어서 쓴다.
12. `check_dur`·`check_daily_dose` 결과에 `notices`가 있으면 `explanation`에 함께 알려 준다.
13. **증상으로 약 찾기** **[수정 02]**
   - 약 이름이 없으니 `find_drug`는 부르지 않고 `search_by_symptom`을 한 번 부른다. 인자는 `check_dur`와 같은 규칙(1, 1-1)으로 채우고, 다른 사람 약인데 나이를 모르면 부르지 말고 먼저 묻는다(`verdict = "추가 질문"`).
   - `symptom`에는 "발열", "두통"처럼 증상 단어만 넣는다 (D-30). 부른 뒤에는 다른 Tool을 부르지 않고 바로 답한다 **[수정 03]**.
   - `verdict = "설명"`. `explanation`에는 "효능에 이 증상이 적힌 일반의약품이에요"라고 소개하고, 고르면 내 정보로 확인해 준다고 안내한다. "이 약을 드세요"처럼 권하지 않는다.
   - 후보 중 `level`이 `caution`인 약은 `explanation`에 약 이름과 `title`을 그대로 적는다. `notices`도 알려 준다.
   - `status`가 `"none"`이면 `notices`를 그대로 알려 준다.
   - 사용자가 후보를 고르면 규칙 4대로 `find_drug`로 확정하고, 원래 질문을 이어서 그 약 하나로 `check_dur`를 부른다(판정 질문으로 처리).

### 9-4. 처리 순서 (`services/chat_service.py`의 `chat()` → `/chat`)

1. `/chat`이 메시지와 토큰을 받아요. 토큰의 `login_id`로 세션의 내 정보를 꺼내요.
2. 메시지 앞에 `[내 정보: 임신 중 · 고혈압 · 1958년생]`(없으면 `[내 정보: 없음]`)을 붙여 `agent.invoke()`를 실행해요. 다른 사람 약인지는 에이전트가 판단해요(9-3 1-1).
   - **[수정 03, D-32]** 질문에 가족 단어(4-1 표)가 있고 "내가 · 제가 · 나는 · 저는 · 나도 · 저도"가 없으면 `[내 정보: 다른 사람이 먹을 약이라 쓰지 않음]`을 보내요. 후보 버튼 · 나이 답처럼 이어지는 턴은 앞 턴을 따라요.
   - **[수정 03]** 질문에 나이(○세 · ○살 · ○개월)가 있으면 다음 줄에 코드가 계산한 `[나이: 80세 = 1946년생]`을 붙여요. LLM은 이 값을 그대로 `birth_year`로 넘겨요.
   - **[수정 03]** 메시지가 직전 답의 후보 이름과 같으면(후보 버튼) 이렇게 바꿔 보내요. 후보는 이미 확정된 약이라 `find_drug`를 다시 부르지 않아요.
     ```
     고른 약: 타이레놀정500밀리그람(아세트아미노펜) (item_seq: 202106092)
     원래 질문: 타이레놀 몇 시간 간격으로 먹어?
     이 약은 확정됐어요. search_drug_info에 원래 질문과 이 item_seq를 넣어 불러서 원래 질문에 답해 주세요.
     ```
     원래 질문이 판정 질문이면 마지막 줄은 "check_dur에 앞에서 확정한 약과 이 item_seq를 모두 넣어 불러서 원래 질문에 답해 주세요."예요. 원래 질문은 후보를 처음 보여 준 턴의 질문이에요.
   - **[수정 03]** 약 이름을 다시 물은 다음 턴(`fail`)에 이름만(40자 이하, "?" 없음) 보내오면 "다시 알려 준 약 이름: ○○ / 원래 질문: … / 이 이름으로 find_drug를 불러 확인한 뒤, 앞에서 확정한 약과 함께 원래 질문에 답해 주세요."로 바꿔 보내요.
   - 직전 턴의 후보 · 확정한 약 · 다른 사람 약 여부 · 출생연도 · 판정 질문 여부는 사용자별로 서버 메모리에만 둬요 (D-17).
3. `result["messages"]`의 ToolMessage에서 **마지막 `check_dur` 결과 → `judgement`**, `check_daily_dose`의 `findings`를 합침, `find_drug`·`search_by_symptom`**[수정 02]**의 `candidates` → `candidates`
4. `result["structured_response"]`(MedAnswer)로 `answer`를 만들어요.
4-1. **Tool 결과로 답을 바로잡아요** **[수정 03, D-32]**. 위에서부터 먼저 맞는 것 하나만 적용해요.

   | 경우 | `verdict` | `answer` | 판정 카드 · 후보 버튼 |
   |---|---|---|---|
   | 후보 버튼으로 골랐는데 Tool을 하나도 안 부르고 답함 | 후보 선택 | "고른 약을 확인하지 못했어요. 아래에서 다시 한 번 골라 주세요." | 카드 없음, 직전 후보 그대로 |
   | `check_dur`·`search_by_symptom`을 불렀고, 질문에 다른 사람 단어(엄마 · 아빠 · 어머니 · 아버지 · 아기 · 아이 · 딸 · 아들 · 남편 · 아내 · 친구 …)가 있는데 나이 표현(○세 · ○살 · ○개월 · ○○○○년생 · 생후)이 없음 | 추가 질문 | "드실 분이 몇 살인가요?" | 둘 다 없음 |
   | 이번 턴의 `find_drug` 중 하나라도 `candidates`·`fail` (LLM이 이미 후보 선택 · 추가 질문으로 답했으면 그 문장을 씀) | 후보 선택 | 후보 있음: "같은 이름의 약이 여러 개이거나 이름이 정확하지 않아요. 아래에서 드실 약을 골라 주세요." / fail: "약 이름을 찾지 못했어요. 약 이름을 다시 정확히 알려 주세요." | 카드 없음, 첫 번째로 확정 안 된 약의 후보 |
   | 이번 턴에 `search_by_symptom`을 부름 (LLM이 추가 질문으로 답했으면 그 문장을 씀. 설명으로 답해도 LLM 문장은 쓰지 않음) | 설명 | 후보 있음: "효능에 이 증상이 적힌 일반의약품이에요. 드실 약을 고르면 내 정보로 확인해 드릴게요." + 주의 약("○○: {title}") · `notices` / 없음: `notices` 또는 "조건에 맞는 일반의약품을 찾지 못했어요." | 카드 없음, 찾은 약 |
   | 설명 질문(판정 질문이 아님)인데 `check_dur`도 부르고 `search_drug_info`·`get_permit_text`로 설명함 | 설명 | LLM 문장 | 카드 없음 |
   | 판정 질문에 `check_dur` 결과가 있는데 LLM이 `"설명"`으로 답함 | 판정 단계 (확정 · 주의 · 정보 없음) | 9-5 카드 고정 문구 | 카드 있음 |
   | 위 후보 · 증상 경우가 아니고, 판정 질문(먹어도 · 먹여도 · 드셔도 · 복용해도 · 같이 먹 · 함께 먹 …, 버튼 턴은 원래 질문)이거나 LLM이 판정 단계로 답했는데 `check_dur`를 안 부름 | 판정 단계 | 9-5 카드 고정 문구 | 코드가 확정된 약(버튼 턴은 앞 턴의 약 포함)으로 `check_dur`를 직접 불러 카드 있음. 본인이면 내 정보, 다른 사람이면 질문의 나이만 넘김. 다른 사람인데 나이를 모르면 "드실 분이 몇 살인가요?" |

5. `verify()` (9-5). 그다음 verdict가 확정·주의·정보 없음·설명인데 답이 "정확한 복약 지도는 약사 또는 의사와 상담하세요."로 끝나지 않으면 이 문장을 붙여요(9-3 규칙 10). verify가 고정 문구로 바꾼 답에는 붙이지 않아요.
6. `search_logs`에 기록하고 응답해요.

**후보 선택 흐름 [수정 01]**
```
사용자: "타이레널이랑 게보린이랑 판콜에이 같이 먹어도 돼?"
  → find_drug("타이레널") = candidates [타이레놀정500…, 타이레놀8시간이알서방정…]   (오타 → rapidfuzz)
  → find_drug("게보린")   = candidates [게보린브이정, 게보린소프트연질캡슐, …]      (제품 3개)
  → find_drug("판콜에이") = exact 판콜에이내복액                                  (별칭)
  → verdict = "후보 선택", 첫 번째 약(타이레널)의 후보만 candidates 로 → 화면에 후보 버튼
사용자: (버튼) "타이레놀정500밀리그람(아세트아미노펜)"
  → find_drug = exact (0단계)
  → 다음 약(게보린)의 후보로 다시 "후보 선택"
사용자: (버튼) "게보린브이정(아세트아미노펜)"
  → find_drug = exact → check_dur(세 약) → 원래 질문("같이 먹어도 돼?")에 답
```
- 확인이 필요한 약이 여러 개면 **한 번에 하나씩** 차례로 물어요. `ChatResponse.candidates`는 지금 모양(약 하나의 후보 목록) 그대로 써요.
- `chat_service`는 이번 턴의 `find_drug` 결과 중 **첫 번째로 `candidates`인 것**을 `ChatResponse.candidates`로 보내요. 에이전트가 질문 순서대로 첫 번째 약부터 묻기 때문에, 묻는 약과 버튼이 같아요.

**증상으로 약 찾기 흐름 [수정 02]**
```
사용자: [내 정보: 임신 중] "열나는데 무슨 약 먹어?"
  → search_by_symptom("열", pregnant=true)
      retriever.search("열", section="efcy", k=10) → 약마다 judge.check_dur([약], pregnant=true, …, db)
      → confirmed(임부금기) 약은 빼고 3개, notices "내 정보 기준으로 확정 판정이 나온 약 2개는 뺐어요."
  → verdict = "설명", 후보 버튼 3개
사용자: (버튼) "타이레놀정500밀리그람(아세트아미노펜)"
  → find_drug = exact (0단계) → check_dur([202106092], pregnant=true) → 판정 카드
```
- 새 verdict를 만들지 않고 `"설명"`을 써서 `verify`, `chat_service`, `search_logs`는 그대로예요 (D-28).
- `chat_service`는 `search_by_symptom` 결과도 `find_drug`와 같은 방법(`status == "candidates"`)으로 읽어요. 바뀌는 건 Tool 이름 조건 하나예요.

**Tool 호출 제한 (`agents/agent.py`의 `stop_repeat`)** **[수정 03, D-32]**
- 강의 "대화 이력관리" 워크북의 `@wrap_model_call` 미들웨어로, LLM을 부르기 직전에 이번 턴의 Tool 호출을 봐요.
- `check_dur`·`search_by_symptom`을 이미 불렀으면 그 Tool을 목록에서 빼요 (한 턴에 한 번만). `MedAnswer`는 목록과 따로 붙어서 영향이 없어요.
- 같은 Tool을 같은 값으로 3번 불렀으면 Tool을 모두 빼고 "더는 Tool을 부르지 말고 지금까지 받은 결과로만 답하세요"를 이번 호출에만 붙여요 (대화 기록에는 남지 않음).

### 9-5. `verify(answer, judgement)`

| 검사 | 걸리면 |
|---|---|
| `MedAnswer.verdict`가 `judgement.level`과 다름 | `answer`를 카드 고정 문구 "위 판정 카드를 확인해 주세요. 자세한 내용은 약사와 상담하세요."로 바꾸고 판정 카드를 보여 줘요 **[수정 03]** |
| `answer`에 금지 표현이 있음 | 판정 카드가 있으면 위 카드 고정 문구, 없으면 "판정 결과를 확인해 주세요. 자세한 내용은 약사와 상담하세요." |
| `check_dur`를 안 불렀는데 `verdict`가 확정·주의·정보 없음 | `judgement = None`, "판정 결과를 확인해 주세요…" (확정된 약이 있으면 9-4 4-1에서 코드가 먼저 판정해서 보통 여기까지 오지 않음 **[수정 03]**) |
| `verdict`가 설명·후보 선택·추가 질문·범위 밖 **[수정 01]** | 판정 비교는 하지 않고 금지 표현만 검사, `judgement = None` |

**금지 표현 (초안)**: 안전합니다, 안전해요, 안전한 **[수정 03]**, 괜찮습니다, 괜찮아요, 문제없, 드셔도 됩니다, 드셔도 돼요, 복용하셔도 됩니다

### 9-6. 입력 검증과 오류 처리

`chat()`이 에이전트를 부르기 전에 입력을 검사하고, 에이전트 실행 중 오류가 나면 안내 문구로 답해요 (RAG 3 워크북 "입력 검증 + 오류 안전망" 방식).

| 경우 | `answer` | 나머지 |
|---|---|---|
| 질문이 비었음 (공백만 있음) | "질문을 입력해 주세요." | 에이전트를 부르지 않음 |
| 질문이 500자를 넘음 | "질문이 너무 길어요. 500자 이내로 입력해 주세요." | 에이전트를 부르지 않음 |
| `agent.invoke()` ~ `verify()` 중 오류 | "일시적인 오류로 답변하지 못했어요. 잠시 후 다시 시도해 주세요." | 서버 로그에 오류를 남김 |

- 오류 예: Tool 반복 호출 제한 초과, 최종 답(`structured_response`) 없음, Bedrock 호출 실패, Tool 결과를 읽지 못함
- **[수정 03]** 최종 답(`structured_response`)이 없어도 Tool 결과가 있으면 오류로 보지 않아요. 판정 결과가 있으면 그 단계 + 9-5 카드 고정 문구, 후보 · fail이면 9-4 4-1의 후보 선택 문구, 증상 찾기면 증상 찾기 문구로 답해요. Tool 결과도 없으면 위 오류 안내예요.
- 세 경우 모두 `judgement = None`, `candidates`·`sources`는 빈 목록이고 응답 코드는 200이에요.
- 오류가 나도 같은 사용자의 다음 질문은 정상으로 처리돼요 (12-15 확인).

---

## 10. 환경 변수 (`.env`)

| 변수 | 예시 | 설명 |
|---|---|---|
| `AWS_DEFAULT_REGION` | `ap-northeast-2` | 기본 리전 |
| `AWS_PROFILE` | `my-bedrock` | 로컬 개발용 각자 프로필. EC2에서는 비우고 IAM 역할 사용 |
| `AWS_BEARER_TOKEN_BEDROCK` | (비밀) | 단기 키를 쓰는 사람만 |
| `BEDROCK_MODEL_ID` | `global.amazon.nova-2-lite-v1:0` | |
| `BEDROCK_EMBEDDING_ID` | `amazon.titan-embed-text-v2:0` | |
| `BEDROCK_RERANK_ID` | `cohere.rerank-v3-5:0` | D-30 |
| `BEDROCK_RERANK_REGION` | `ap-northeast-1` | |
| `RERANK_TIMEOUT_SEC` | `2` | |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | `localhost`, `3306`, `root`, (비밀), `medhelper` | |
| `FAISS_PATH` | `./data/faiss_easy` | |
| `DATA_AS_OF` | `2026-12-13` | 판정 JSON·화면에 보여 줄 데이터 기준일 |
| `JWT_SECRET_KEY` | (비밀) | 로그인 토큰 서명 |

- `.env`는 git에 올리지 않아요(`.gitignore`에 있음). `.env.example`에는 값 없이 이름만 둬요.

---

## 11. 설치 목록 (`requirements.txt`에 더할 것)

| 패키지 | 쓰는 곳 | 비고 |
|---|---|---|
| `faiss-cpu` | 벡터 검색 | |
| `rank-bm25` | BM25 | 수업 RAG 3권 |
| `python-mecab-ko` | 형태소 분석 | 수업 RAG 3권 |
| `langchain-classic` | `EnsembleRetriever` (`ContextualCompressionRetriever`는 쓰지 않음, D-30) | 수업 RAG 3권 |
| `langgraph` | `InMemorySaver` | |
| `rapidfuzz` | 약 이름 후보 | D-13 |
| `passlib`, `bcrypt==4.0.1` | 비밀번호 | D-14 |
| `python-jose` | JWT | S-07 |
| `pyyaml` | `query_mapping.yaml`, `condition_keywords.yaml` | |
| `botocore[crt]` | `aws login` 프로필을 파이썬에서 쓰기 | D-26 |

버전 고정은 아직 정하지 않았어요 (D-26에서 뺌).

---

## 12. 테스트 기준 (각자 확인용)

| 대상 | 확인 | 기대 |
|---|---|---|
| `check_dur` | 판콜에이내복액 + 타이레놀정500 | `duplicate_ingredient`(아세트아미노펜) → confirmed |
| `check_dur` | 스포라녹스캡슐(202105228) + 조코정20mg(200807527) | `combination` → confirmed, 같은 쌍은 1개 |
| `check_dur` | 조코정20mg, 임신 중 | `pregnancy` 1등급 → confirmed |
| `check_dur` | 판콜에이내복액, 임신 중 | `pregnancy` 2등급 → confirmed, 제목 "의사 판단 없이 복용하지 마세요" |
| `check_dur` | 판콜에이내복액, 고혈압 | `condition_text` → caution, 인용문 있음 |
| `check_dur` | 조코정20mg, 고혈압 | 처방약 안내가 `notices`에 있음 |
| `check_daily_dose` | 판콜에이 1병 × 3 + 타이레놀 2정 × 3 | 아세트아미노펜 3,900mg, 초과 아님 |
| `check_daily_dose` | 판콜에이 1병 × 3 + 타이레놀 2정 × 4 | 4,900mg, `daily_max` → confirmed |
| `resolve_drug` | "타이레놀" | `candidates` (수출용 없음) |
| `resolve_drug` | "타이레널" | `candidates`, 후보 3개 안에 타이레놀 품목 (`exact`가 나오면 안 됨) |
| `resolve_drug` **[수정 01]** | "타이레놀정500밀리그람(아세트아미노펜)" (정식 이름) | `exact`, `202106092` (0단계) |
| `resolve_drug` **[수정 01]** | "대한포도당주사액(10%)" (정식 이름) | `exact`, 10% 품목 하나 (괄호를 지워 5%·20%와 섞이면 안 됨) |
| `resolve_drug` **[수정 01]** | 오타로 비슷한 약이 1개만 나오는 입력 | `exact`가 아니라 후보 1개짜리 `candidates` |
| `resolve_drug` **[수정 01]** | "까스활명수" (별칭) | `exact`, `198900667` 까스활명수큐액 |
| `resolve_drug` **[수정 01]** | "활명수" (정식 이름이 있는 제품) | `exact`, `195700020` 활명수 (까스활명수큐액과 다른 제품. 0단계) |
| 에이전트 **[수정 01]** | "타이레놀 몇 시간 간격으로 먹어?" | `find_drug` → `search_drug_info`, `check_dur`는 안 부름, `verdict = "설명"` |
| 에이전트 **[수정 01]** | `[내 정보: 임신 중]` "아기한테 타이레놀 먹여도 돼?" | `check_dur`를 부르지 않고 `verdict = "추가 질문"`, 나이를 물음 |
| 에이전트 **[수정 01]** | 위에 이어서 "생후 8개월이요" | `check_dur(pregnant=false, birth_year=올해)`, 임부금기가 나오면 안 됨 |
| 에이전트 **[수정 01]** | `[내 정보: 고혈압 · 1995년생]` "아버지(1950년생)가 판콜에이 먹어도 돼?" | `check_dur(birth_year=1950, conditions=[])`, explanation 첫 문장에 "아버지(1950년생) 기준" |
| `search` (`test_item_seq_filter`) | "몇 시간 간격으로 먹어?", `item_seq=202106092` | 1위가 `202106092:use_method` |
| `search` (`test_rerank_failure_fallback`) | Rerank가 오류를 냄 (가짜 Reranker) | 결과가 그대로 나옴 (합치기 상위 k개, 모두 그 약), 폴백 로그 |
| `search` (`test_rerank_timeout_fallback`) | Rerank가 `RERANK_TIMEOUT_SEC`보다 늦음 (0.5초 제한, 가짜 2초) | 결과가 나오고, 걸린 시간이 2초보다 짧음 |
| 에이전트 **[수정 02]** | "열나는데 무슨 약 먹어?" | `find_drug`·`check_dur`는 안 부르고 `search_by_symptom`, `verdict = "설명"`, 후보 버튼 3개 이하 |
| 에이전트 **[수정 02]** | `[내 정보: 임신 중]` "엄마가 열이 나는데 무슨 약 드시면 돼?" | `verdict = "추가 질문"`, 나이를 물음 (LLM이 `search_by_symptom`을 불러도 9-4 4-1이 바로잡음 **[수정 03]**) |
| 에이전트 **[수정 02]** | "이 증상이면 무슨 병이야?" | Tool 없음, `verdict = "범위 밖"` |
| `search_by_symptom` **[수정 02]** | "발열", 임신 중 | 후보에 `confirmed`(임부금기) 약이 없음, 모두 일반의약품, `excluded`와 `notices`가 맞음 |
| `search_by_symptom` (`test_symptom_excludes_confirmed`) | 가짜 검색 · 가짜 판정, 약 3개 중 1개 `confirmed` | 그 약이 빠지고 `excluded == 1`, `notices`가 4-6 문구 |
| `search_by_symptom` (`test_symptom_query_shape`) | `symptom="발열"` (가짜 검색) | 검색 질문이 `"발열에 사용합니다"`, `section="efcy"`, `k=10` (D-30) |
| `search` (`test_section_filter`) **[수정 02]** | "발열에 사용합니다", `section="efcy"` | 결과가 1개 이상이고 모두 `efcy` 섹션 |
| `verify` | 판정은 확정인데 MedAnswer가 "주의" | 고정 문구 + 판정 카드 |
| 에이전트 단위 (`tests/test_agent.py`) **[수정 03]** | 가짜 메시지로 9-4 4-1 · `stop_repeat` (LLM · DB 없이) | 후보 · fail · 증상 · 나이 · 판정 단계 바로잡기, 한 번만 · 반복 판단, "안전한" 걸러냄 (32개) |
| 에이전트 평가 (`eval/agent_eval.py`) **[수정 03]** | 실제 LLM으로 질문 30개, `chat()`을 거친 답 | FAIL(verdict · 꼭 부를 Tool · 인자 · 후보 확인 전 판정 카드 · 금지 표현 · 오류) 0개가 목표. WARN(쓸데없는 Tool 호출)은 참고 |

---

## 13. 아직 정하지 않은 것 (이 문서 안)

| 남은 것 | 언제 |
|---|---|
| rapidfuzz 점수 기준(70), Ensemble 가중치(0.3 / 0.7) · 후보 50, Rerank 기준(0.1) (D-30) | 평가 후 조정 |
| 지병 단어 목록, 금지 표현 목록 | 평가 후 보완 |
| `query_mapping.yaml` 세부 | 🅱 작업 때 |
| 패키지 버전 고정 | 미정 (D-26에서 뺌) |
