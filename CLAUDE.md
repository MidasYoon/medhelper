# CLAUDE.md — 복약 도우미 팀 규칙

이 저장소에서 일하는 모든 Claude Code가 따르는 규칙이에요.

## 시작할 때
- 작업 전에 `docs/`를 읽는다: `01_overview.md`(큰 틀) → `02_decisions.md`(결정) → `03_spec.md`(함수·JSON·DB 칸) → `04_plan.md`(순서·담당).
- 답과 코드는 `docs/` 기준으로 한다. 기획서 v4_1·세부 개발 계획서와 다르면 **`docs/`가 우선**이다.
- 사용자에게 어느 갈래(🅰 뼈대 + 에이전트 = 서준 / 🅱 판정 = 황승아 / 🅲 검색 = 공석현)를 맡았는지 모르면 먼저 묻는다.

## 멈추고 물을 때
- `docs/`에 없는 기능, 이름, 함수 모양이 필요할 때
- `docs/`와 다르게 만들어야 할 것 같을 때
- 두 가지로 읽히는 곳이 있을 때 (짐작으로 고르지 않는다)

## 파일
- **내 갈래의 파일만 고친다.** 파일 주인은 `04_plan.md` 5장.
- **공용 파일은 고치지 않는다**: `main.py`, `core/`, `database/`, `schemas/`, `models/`, `requirements.txt`, `.env.example`, `.gitignore`. 바꿔야 하면 이유를 적어 사용자에게 알린다.
- 함수 이름과 입출력은 `03_spec.md` 그대로 쓴다.

## 데이터
- DB는 MySQL `medhelper`(테이블 8개)다. **테이블을 만들거나 지우거나 구조를 바꾸지 않는다.** `run_all.bat`을 실행하지 않는다 (다시 실행하면 테이블을 지우고 새로 만든다).
- 접속은 `charset=utf8mb4`.
- 판정은 DB 조회 코드로만 한다. LLM에게 판정을 맡기지 않는다.

## Git
- master에 직접 push하지 않는다 (예외: `docs/02_decisions.md` D-26). 내 브랜치(`feat/agent`, `feat/judge`, `feat/search`)에서 커밋하고 PR로 합친다.
- 커밋 전에 바뀐 파일 목록을 사용자에게 보여 준다. 커밋 메시지는 `접두어: 내용` (feat, fix, chore, docs, test, refactor).
- 올리지 않는다: `.env`, `data/faiss_easy/`, `__pycache__/`, `.venv/`

## 비밀 값
- 비밀번호, API 키, 토큰을 코드·커밋·답에 쓰지 않는다. `.env`에서 읽는다.

## 설치
- 새 패키지가 필요하면 설치하지 말고 사용자에게 알린다 (`requirements.txt`는 공용 파일).
