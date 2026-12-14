# 03. 세부 명세 (spec)

- 프로젝트: 복약 도우미
- 처음 만든 날: 2026-12-14 (D1)
- 상태: **초안** (팀 확인 전). 1장의 "이 문서에서 새로 제안한 것"을 확인받으면 확정이에요.
- 이 문서의 자리: **코드를 쓸 때 보는 문서**예요. Tool·함수의 입출력, 판정 JSON, 판정 규칙과 문구, 쓰는 DB 칸, API 주소, 폴더 구조를 정해요. 왜 그렇게 정했는지는 `02_decisions.md`에 있어요.
- 규칙: 여기 적힌 이름과 모양은 **세 명이 합의하지 않으면 바꾸지 않아요.** 바꿀 때는 `02_decisions.md`에 먼저 적어요.

---

## 1. 이 문서에서 새로 제안한 것 (팀 확인 필요)

`02_decisions.md`에 없던 세부를 정하느라 새로 제안한 것이에요. 확인받으면 `02_decisions.md`에 D-27부터 옮겨 적어요.

| 번호 | 제안 | 이유 |
|---|---|---|
| S-01 | 지병·상호작용 "주의"는 RAG가 아니라 **`check_dur` 안에서 글자 검색**으로 찾는다 (5-4) | 판정은 같은 입력에 항상 같은 결과여야 해요(설계 원칙 1). 주의사항 글에서 단어를 찾는 건 코드로 정확히 할 수 있어요. RAG(`search_drug_info`)는 설명에만 써요 |
| S-02 | 노인주의·투여기간주의는 **주의(노랑)** (5-3) | DUR 이름부터 "주의"이고, 금지가 아니라 조심해서 쓰라는 규칙이에요 |
| S-03 | 출생연도만 알 때 나이는 **두 가지(올해 − 출생연도, 그 − 1)를 다 따져서 하나라도 걸리면 해당** (5-3) | 생일을 몰라서 만 나이가 1살 차이 날 수 있어요. "놓치지 않기" 쪽으로 해요 |
| S-04 | 이름에 "수출"이 들어간 품목은 **약 이름 후보에서 뺀다** (4-1) | 수출용 품목이 3,942개예요. "판콜에이"를 치면 수출용까지 후보로 나와요 |
| S-05 | 판정 JSON 모양을 뼈대 코드에서 **네 군데 바꾼다** (3장) | 출생연도(D-16), 임부 등급(D-08), 어느 약끼리인지 표시, 투여기간주의 |
| S-06 | `check_daily_dose`는 약마다 복용량을 받는다 (`doses` 목록) (4-3) | ROLES.pdf는 복용량 하나만 받는데, 약이 두 개면 복용량도 두 개예요 |
| S-07 | 로그인은 **수업 FastAPI 9장의 JWT** 방식 (7장) | 뼈대 코드는 주소에 `username`을 그냥 넣어서 남의 이름으로도 요청할 수 있어요. 수업에서 배운 방식이에요 |
| S-08 | `search_logs`에는 입력 위치(채팅/검색)를 이번엔 남기지 않는다 (6장) | 표에 칸이 없어요. 공용 DB 구조를 바꾸면 `run_all.bat`을 다시 돌릴 때 사라져요 |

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
│  └─ search_tools.py                search_drug_info
├─ agents/
│  ├─ med_agent.py                   create_agent, chat()
│  └─ prompts.py                     SYSTEM_PROMPT, MedAnswer
├─ services/
│  ├─ name_resolver.py               resolve_drug()
│  ├─ judge.py                       판정 로직 (check_dur·check_daily_dose가 부름)
│  ├─ verify.py                      verify()
│  └─ chat·drug·auth·profile_service.py
├─ routes/                           chat·drug·auth·profile_route.py
├─ frontend/src/pages/               ChatPage.jsx(채팅), SearchPage.jsx(약품 검색), LoginPage.jsx(로그인·내 정보) (React + Vite, D-25)
├─ data/
│  ├─ query_mapping.yaml             질문 유형 8종 → 데이터 경로
│  ├─ aliases.csv                    약 별칭 (예: 타이레널 → 202106092)
│  ├─ condition_keywords.yaml        지병 → 찾을 단어 (5-4)
│  └─ faiss_easy/                    FAISS 인덱스 (git에 안 올림)
├─ tests/                            test_judge.py, test_resolver.py, test_retriever.py
└─ eval/                             평가셋, 평가 스크립트
```

- `.gitignore`에 `data/faiss_easy/`를 더해요.
- `services/judge.py`는 ROLES.pdf에 없던 파일이에요. Tool(`@tool`)은 LLM용 겉모양이고, 판정 계산은 여기 두면 **LLM 없이 테스트**할 수 있어요.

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

에이전트에 넣는 Tool은 5개예요. Tool은 결과를 **문장이 아니라 JSON 문자열**로 돌려줘요(`search_drug_info`만 근거 목록 문자열).

| Tool | 감싸는 함수 | 파일 |
|---|---|---|
| `find_drug` | `resolve_drug` | `tools/drug_tools.py` → `services/name_resolver.py` |
| `check_dur` | `judge.check_dur` | `tools/drug_tools.py` → `services/judge.py` |
| `check_daily_dose` | `judge.check_daily_dose` | `tools/drug_tools.py` → `services/judge.py` |
| `get_permit_text` | (DB 조회) | `tools/drug_tools.py` |
| `search_drug_info` | `search` | `tools/search_tools.py` → `rag/retriever.py` |

### 4-1. `resolve_drug(text) -> dict` / `find_drug(name: str) -> str`

**출력**
```json
{"status": "exact" | "candidates" | "fail",
 "item_seq": "202106092",            // exact일 때만
 "item_name": "타이레놀정500밀리그람(아세트아미노펜)",
 "candidates": [{"item_seq": "...", "item_name": "...", "score": 87.5}]}   // 최대 3개
```

**순서**
1. **정규화**: 앞뒤 공백·가운데 공백 제거, 소문자, 용량 표기 통일(`mg`·`밀리그람`·`밀리그램` → `밀리그램`), 괄호와 괄호 안 글자 제거
2. `aliases.csv`에 있으면 → 그 `item_seq`로 `exact`
3. `products.name_normalized`를 같은 규칙으로 정규화한 값과 **정확히 같은 것이 1개** → `exact`
4. 정규화 값이 입력으로 **시작하는 품목이 2개 이상** → `candidates` (예: "타이레놀" → 4개 중 3개)
5. rapidfuzz 점수(초깃값, 평가 후 조정): 90점 이상이 1개 → `exact` / 70 ~ 90점 → 상위 3개 `candidates` / 70점 미만 → `fail`
6. 이름에 "수출"이 들어간 품목은 후보에서 뺌 (S-04)

- 품목 이름 목록은 서버를 켤 때 한 번 메모리에 올려 둬요(35,179개 중 수출 제외).
- 결과는 `search_logs`에 기록해요(6장).

### 4-2. `check_dur(item_seqs, pregnant=False, birth_year=None, conditions=[]) -> str`

**입력**
| 이름 | 모양 | 예 |
|---|---|---|
| `item_seqs` | `list[str]`, 1개 이상 | `["196800036", "202106092"]` |
| `pregnant` | `bool` | `true` |
| `birth_year` | `int \| None` | `1958` |
| `conditions` | `list[str]` (지병 8종 중) | `["고혈압"]` |

- 에이전트는 메시지 첫 줄 `[내 정보: …]`에서 값을 읽어 넘겨요(D-15).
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

### 4-5. `search(query, item_seq=None, k=5) -> list[dict]` / `search_drug_info(query, item_seq=None) -> str`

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

---

## 5. 판정 규칙 (`services/judge.py`)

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
- 다른 약의 `mtral_nm`을 그대로 찾고, 끝에 붙은 염 이름(염산염, 나트륨, 칼륨, 말레산염, 시트르산염, 무수물 등)을 뗀 이름으로도 찾아요.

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
- 모든 답변 끝: "참고용이며 정확한 복약 지도는 약사 또는 의사와 상담하세요."

---

## 6. DB에서 쓰는 서비스 표

| 표 | 쓰는 칸 | 안 쓰는 칸 |
|---|---|---|
| `users` | `user_id`, `login_id`, `password_hash`, `created_at` | `is_pregnant`, `birth_year`, `conditions` (D-17: 건강 정보는 세션에만) |
| `search_logs` | `user_id`, `query`(입력한 이름), `correction`(고른 약 이름), `item_seqs`, `verdict`, `latency_ms`, `created_at` | — |

- `verdict`는 `확정`·`주의`·`정보 없음`만 들어가요. 후보 선택·범위 밖은 `NULL`이에요.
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

**로그인 방식 (S-07)**
- 수업 FastAPI 9장 방식: 비밀번호는 bcrypt(D-14), 로그인하면 JWT 발급, 요청 헤더 `Authorization: Bearer {token}`.
- 토큰이 없으면 `guest`로 처리해요(내 정보 없음, `thread_id = "guest"`).
- `Profile`의 `age_group`·`save_consent`는 지워요(D-16, D-17).

### 7-1. `ChatResponse`

```python
class ChatResponse(BaseModel):
    answer: str                        # MedAnswer를 문장으로 합친 것, 또는 verify의 고정 문구
    judgement: Judgement | None        # 확정·주의·정보 없음일 때
    candidates: list[Candidate] = []   # 후보 선택일 때 (find_drug 결과)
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
| 같은 본문 | `content_hash`가 같으면 한 번만 임베딩하고 벡터를 같이 써요 (고유 본문 약 12,197개) |
| 저장 | `FAISS.from_embeddings(...)` → `save_local(FAISS_PATH)` |
| 끝나면 | 임베딩한 줄의 `embedded_at`을 지금 시각으로 기록 |

섹션 한글명: `efcy` 효능 / `use_method` 사용법 / `atpn_warn` 경고 / `atpn` 주의사항 / `intrc` 상호작용 / `se` 부작용 / `deposit` 보관법

### 8-2. 검색 (`retriever.py`의 `search`)

1. **BM25**: MeCab `morphs`로 자른 `BM25Retriever`, 후보 20개
2. **벡터**: FAISS, 후보 20개
3. **합치기**: `EnsembleRetriever(weights=[0.5, 0.5])` (초깃값, 평가 후 조정)
4. **약 필터**: `item_seq`가 있으면 그 약의 문서만 남겨요
5. **같은 글 합치기**: `content_hash`가 같은 문서는 하나만 남겨요
6. **Rerank**: `ContextualCompressionRetriever` + `BedrockRerank`(`amazon.rerank-v1:0`, 도쿄, `top_n=5`)
   - Rerank 질문 = 사용자 질문 + 내 정보(예: "임신 중, 고혈압")
   - 점수 0.2 미만은 버려요 (초깃값. 12-14 확인에서 Amazon Rerank 1위 점수가 0.0126이었어요. 0.2면 결과가 다 버려질 수 있어서 🅲 작업 때 실제 데이터로 다시 정해요)
7. **실패·지연**: `with_fallbacks`로, Rerank가 실패하거나 2초(`RERANK_TIMEOUT_SEC`)를 넘으면 3 ~ 5번 결과의 상위 5개를 써요

---

## 9. 에이전트 (`agents/`)

### 9-1. 설정

| 항목 | 값 |
|---|---|
| model | `core/llm.py`의 `get_llm()` → Nova 2 Lite, temperature 0.0 |
| tools | 4장의 5개 |
| system_prompt | 9-3 |
| response_format | `MedAnswer` (9-2) |
| middleware | `SummarizationMiddleware` (4,000토큰 넘으면 요약, 최근 메시지 10개 유지) |
| checkpointer | `InMemorySaver`, `thread_id = login_id` (없으면 `"guest"`) |

### 9-2. `MedAnswer`

```python
class MedAnswer(BaseModel):
    verdict: Literal["확정", "주의", "정보 없음", "후보 선택", "범위 밖"]
    findings: list[str]        # 판정 근거 요약 (Tool 결과 문구 그대로)
    my_info_notes: list[str]   # 내 정보 관련 주의
    explanation: str           # 쉬운 설명, 5문장 이내
    sources: list[str]
```
- `verdict` ↔ `Judgement.level`: 확정 = `confirmed`, 주의 = `caution`, 정보 없음 = `unknown`

### 9-3. 시스템 프롬프트에 넣을 규칙

1. 메시지 첫 줄 `[내 정보: …]`를 읽어 `check_dur`의 `pregnant`·`birth_year`·`conditions`로 넘긴다.
2. 약 이름이 나오면 **먼저 `find_drug`**를 부른다. `candidates`·`fail`이면 판정하지 않고 `verdict = "후보 선택"`으로 답한다.
3. 같이 먹어도 되는지 묻는 질문은 **반드시 `check_dur`**를 부른다. 개수·횟수를 말했으면 `check_daily_dose`도 부른다.
4. 판정 문구(`title`, `detail`)는 **바꾸거나 부드럽게 하지 않고** 그대로 쓴다.
5. 설명은 `search_drug_info`(e약은요가 있는 약) 또는 `get_permit_text`(없는 약) 결과 문장만 근거로 쓴다. 없으면 "제공된 자료에 없어요"라고 한다.
6. 약과 관계없는 질문, 진단·처방 요구("이 증상이면 무슨 약?")는 Tool 없이 `verdict = "범위 밖"`으로 안내한다.
7. "안전합니다", "괜찮아요" 같은 말을 하지 않는다.
8. 한국어로, 쉬운 말로, 설명은 5문장 이내.

### 9-4. 처리 순서 (`chat()` → `/chat`)

1. `/chat`이 메시지와 토큰을 받아요. 토큰의 `login_id`로 세션의 내 정보를 꺼내요.
2. 메시지 앞에 `[내 정보: 임신 중 · 고혈압 · 1958년생]`(없으면 `[내 정보: 없음]`)을 붙여 `agent.invoke()`를 실행해요.
3. `result["messages"]`의 ToolMessage에서 **마지막 `check_dur` 결과 → `judgement`**, `check_daily_dose`의 `findings`를 합침, `find_drug`의 `candidates` → `candidates`
4. `result["structured_response"]`(MedAnswer)로 `answer`를 만들어요.
5. `verify()` (9-5)
6. `search_logs`에 기록하고 응답해요.

### 9-5. `verify(answer, judgement)`

| 검사 | 걸리면 |
|---|---|
| `MedAnswer.verdict`가 `judgement.level`과 다름 | `answer`를 고정 문구 "판정 결과를 확인해 주세요. 자세한 내용은 약사와 상담하세요."로 바꾸고 판정 카드만 보여 줘요 |
| `answer`에 금지 표현이 있음 | 위와 같음 |
| `check_dur`를 안 불렀는데 `verdict`가 확정·주의·정보 없음 | `judgement = None`, 위 고정 문구 |

**금지 표현 (초안)**: 안전합니다, 안전해요, 괜찮습니다, 괜찮아요, 문제없, 드셔도 됩니다, 드셔도 돼요, 복용하셔도 됩니다

---

## 10. 환경 변수 (`.env`)

| 변수 | 예시 | 설명 |
|---|---|---|
| `AWS_DEFAULT_REGION` | `ap-northeast-2` | 기본 리전 |
| `AWS_PROFILE` | `my-bedrock` | 로컬 개발용 각자 프로필. EC2에서는 비우고 IAM 역할 사용 |
| `AWS_BEARER_TOKEN_BEDROCK` | (비밀) | 단기 키를 쓰는 사람만 |
| `BEDROCK_MODEL_ID` | `global.amazon.nova-2-lite-v1:0` | |
| `BEDROCK_EMBEDDING_ID` | `amazon.titan-embed-text-v2:0` | |
| `BEDROCK_RERANK_ID` | `amazon.rerank-v1:0` | |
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
| `langchain-classic` | `EnsembleRetriever`, `ContextualCompressionRetriever` | 수업 RAG 3권 |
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
| `resolve_drug` | "타이레널" | 후보 3개 안에 타이레놀 품목 |
| `search` | "타이레놀 몇 시간 간격", `item_seq=202106092` | 상위에 `202106092:use_method` |
| `search` | Rerank를 일부러 끊음 | 결과가 그대로 나옴 |
| `verify` | 판정은 확정인데 MedAnswer가 "주의" | 고정 문구 + 판정 카드 |

---

## 13. 아직 정하지 않은 것 (이 문서 안)

| 남은 것 | 언제 |
|---|---|
| rapidfuzz 점수 기준(90 / 70), Ensemble 가중치(0.5 / 0.5), Rerank 기준(0.2) | 평가 후 조정 |
| 지병 단어 목록, 금지 표현 목록 | 평가 후 보완 |
| `query_mapping.yaml` 세부 | 🅱 작업 때 |
| 패키지 버전 고정 | 미정 (D-26에서 뺌) |
