import re
from datetime import date

from agents import agent as med_agent
from schemas.chat_schema import Candidate, ChatRequest, ChatResponse, Judgement
from services.profile_service import get_profile
from services.verify import CARD_ANSWER, verify

MAX_LENGTH = 500
EMPTY_ANSWER = "질문을 입력해 주세요."
TOO_LONG_ANSWER = f"질문이 너무 길어요. {MAX_LENGTH}자 이내로 입력해 주세요."
ERROR_ANSWER = "일시적인 오류로 답변하지 못했어요. 잠시 후 다시 시도해 주세요."

# 판정 · 설명이 아닌 답은 고정 문구
OUT_OF_SCOPE_ANSWER = "약 복용 상담만 도와드릴 수 있어요. 진단이나 용량 변경은 약사 또는 의사와 상담하세요."
AGE_ANSWER = "드실 분이 몇 살인가요?"
PICK_ANSWER = "같은 이름의 약이 여러 개이거나 이름이 정확하지 않아요. 아래에서 드실 약을 골라 주세요."
NAME_AGAIN_ANSWER = "약 이름을 찾지 못했어요. 약 이름을 다시 정확히 알려 주세요."
SYMPTOM_ANSWER = "효능에 이 증상이 적힌 일반의약품이에요. 드실 약을 고르면 내 정보로 확인해 드릴게요."
SYMPTOM_NONE_ANSWER = "조건에 맞는 일반의약품을 찾지 못했어요."

# 이어지는 턴은 원래 질문과 함께 보냄 (처리는 코드가 들고 있는 원래 질문으로 함)
FOLLOW_MESSAGE = "원래 질문: {question}\n사용자 답: {answer}\nconsult를 불러 원래 질문에 이어서 답해 주세요."
RETRY_MESSAGE = "consult를 먼저 불러서 그 결과로 답해 주세요."

# 다른 사람이 먹을 약인지, 질문에 나이가 있는지
OTHER_PERSON = re.compile(
    r"엄마|아빠|어머니|아버지|어머님|아버님|할머니|할아버지|아기|애기|아이|딸|아들|남편|아내|와이프|친구|동생|언니|오빠|누나|부모님|손자|손녀"
)
# 가족 단어가 있어도 본인이 먹는 약인 경우 ("열이 나는데"의 "나는"은 빼려고 띄어 쓴 말만 봄)
SELF = re.compile(r"(^|\s)(내가|제가|나는|저는|나도|저도)(\s|$)")
AGE = re.compile(r"\d+\s*(세|살|개월)|\d{4}\s*년생|생후")
AGE_YEARS = re.compile(r"(\d+)\s*(세|살)")
AGE_MONTHS = re.compile(r"(\d+)\s*개월")
BORN_YEAR = re.compile(r"(\d{4})\s*년생")

CLOSING = "정확한 복약 지도는 약사 또는 의사와 상담하세요."
CLOSING_VERDICTS = {"확정", "주의", "정보 없음", "설명"}

# 직전 턴 상태 (서버 메모리에만 둠)
_last_turn: dict[str, dict] = {}


def reset_chat(login_id: str) -> None:
    # 대화 기록과 직전 턴 상태를 지움 (로그아웃할 때)
    med_agent.checkpointer.delete_thread(login_id)
    _last_turn.pop(login_id, None)


def _birth_year(question: str) -> int | None:
    # 질문에 나온 나이를 출생연도로 (1살 미만이면 올해)
    year = date.today().year
    if m := BORN_YEAR.search(question):
        return int(m.group(1))
    if m := AGE_YEARS.search(question):
        return year - int(m.group(1))
    if m := AGE_MONTHS.search(question):
        return year - int(m.group(1)) // 12
    return year if "생후" in question else None


def _target(login_id: str, other: bool, birth_year: int | None) -> dict:
    # 판정 대상 정보 (다른 사람이면 질문의 나이만 씀)
    if other:
        return {"pregnant": False, "birth_year": birth_year, "conditions": []}
    p = get_profile(login_id)
    return {"pregnant": p.pregnant, "birth_year": p.birth_year, "conditions": list(p.conditions)}


def _follow(question: str, prev: dict) -> tuple[dict | None, dict]:
    # 이어지는 턴이면 (원래 질문, 확정한 약) 을 돌려줌, 아니면 (None, {})
    req, confirmed, asked = prev.get("req"), dict(prev.get("confirmed", {})), prev.get("asked")
    picked = next((c for c in prev.get("candidates", []) if c["item_name"] == question), None)
    if picked and prev.get("symptom"):
        # 증상으로 찾은 약을 고르면 그 약 하나로 판정
        return {"kind": "판정", "drug_names": [question]}, {question: picked["item_seq"]}
    if picked:
        confirmed[asked] = picked["item_seq"]
        return req, confirmed
    if asked == "age" and AGE.search(question):
        return req, confirmed
    # 약 이름을 못 찾아 다시 물었으면 짧은 답을 새 이름으로 씀
    if asked is not None and asked != "age" and not prev.get("candidates") and len(question) <= 40 and "?" not in question:
        names = [question if n == asked else n for n in req.get("drug_names") or []] or [question]
        return {**req, "drug_names": names}, confirmed
    return None, {}


def _evidence(out: dict) -> str:
    # 찾은 설명 글의 첫 근거 본문, 예: "[근거1] (0.39) 게보린정 · 사용법: 본문" → "게보린정 · 사용법: 본문"
    for text in out["texts"]:
        if text.startswith("[근거"):
            return text.split("\n[근거")[0].split(") ", 1)[-1]
    return ""


def _grounded(explanation: str, names: list[str]) -> bool:
    # 설명에 물어본 약 이름이 나오는지 (안 나오면 LLM 이 다른 약 이야기를 지어낸 것으로 봄)
    # 버튼 이름은 길어서 앞 세 글자만 봄, 예: 타이레놀8시간이알서방정(아세트아미노펜) → 타이레
    return not names or any(re.split(r"[(\s]", n)[0][:3] in explanation for n in names)


def _answer(out: dict, med, names: list[str]) -> str:
    verdict = out["verdict"]
    if verdict == "범위 밖":
        return OUT_OF_SCOPE_ANSWER
    if verdict == "추가 질문":
        return AGE_ANSWER
    if verdict == "후보 선택":
        return PICK_ANSWER if out["candidates"] else NAME_AGAIN_ANSWER
    if out["symptom"]:
        return " ".join([SYMPTOM_ANSWER] + out["notices"]) if out["candidates"] else " ".join(out["notices"]) or SYMPTOM_NONE_ANSWER
    if med and _grounded(med.explanation, names):
        return med.explanation
    # 근거 없는 설명이면 판정은 카드만, 설명은 찾은 글을 그대로 보여 줌
    return _evidence(out) if out["verdict"] == "설명" and _evidence(out) else CARD_ANSWER


def _sources(out: dict, judgement: Judgement | None) -> list[str]:
    sources = [f.source for f in judgement.findings] if judgement else []
    names = [name for name, _ in out["calls"]]
    if "search_drug_info" in names:
        sources.append("e약은요")
    if "get_permit_text" in names:
        sources.append("의약품 허가정보")
    return list(dict.fromkeys(sources))


def chat(req: ChatRequest, login_id: str) -> ChatResponse:
    # 입력 검증
    question = (req.message or "").strip()
    if not question:
        return ChatResponse(answer=EMPTY_ANSWER)
    if len(question) > MAX_LENGTH:
        return ChatResponse(answer=TOO_LONG_ANSWER)

    prev = _last_turn.get(login_id, {})
    # 위쪽 답의 옛 버튼을 누르면 그 버튼을 보여 준 턴을 이어 감
    buttons = prev.get("buttons", {})
    if question not in [c["item_name"] for c in prev.get("candidates", [])] and question in buttons:
        prev = buttons[question]
    pending, confirmed = _follow(question, prev)

    # 누구의 약인지 (이어지는 턴은 앞 턴을 따름)
    if pending:
        other = prev.get("other", False)
        birth = _birth_year(question) or prev.get("birth_year")
        original = prev.get("question", "")
    else:
        other = bool(OTHER_PERSON.search(question)) and not SELF.search(question)
        birth = _birth_year(question)
        original = question

    ctx = {"question": question, "target": _target(login_id, other, birth), "other": other, "confirmed": confirmed,
           "last_items": prev.get("items", []), "pending": pending}
    message = FOLLOW_MESSAGE.format(question=original, answer=question) if pending else question
    config = {"configurable": {"thread_id": login_id}, "recursion_limit": 20}

    # 에이전트 · Tool 처리 중 오류가 나면 안내 문구로 응답
    try:
        holder = {}
        agent = med_agent.make_agent(ctx, holder)
        result = agent.invoke({"messages": [{"role": "user", "content": message}]}, config)
        # consult 를 안 부르고 답했으면 한 번 더 부르게 함
        if "outcome" not in holder:
            result = agent.invoke({"messages": [{"role": "user", "content": RETRY_MESSAGE}]}, config)
        if "outcome" not in holder:
            raise RuntimeError("consult 를 부르지 않음")
        out = holder["outcome"]
        judgement = Judgement(**out["judgement"]) if out["judgement"] else None
        verdict = out["verdict"]
        # 물어본 약 이름 (이름 없이 이어 물으면 직전 턴의 이름)
        names = list(out["confirmed"]) or prev.get("names", [])
        answer, judgement = verify(verdict, _answer(out, result.get("structured_response"), names), judgement)
        if verdict in CLOSING_VERDICTS and not answer.endswith(CLOSING) and answer != CARD_ANSWER:
            answer = f"{answer} {CLOSING}"
    except Exception as e:
        print(f"[에이전트 오류] {type(e).__name__}: {e}")
        return ChatResponse(answer=ERROR_ANSWER)

    candidates = [Candidate(**c) for c in out["candidates"]]
    state = {
        "req": holder["req"], "confirmed": out["confirmed"], "asked": out["asked"],
        "candidates": out["candidates"], "symptom": out["symptom"], "items": out["items"] or prev.get("items", []),
        "other": other, "birth_year": birth, "question": original, "calls": out["calls"], "names": names,
    }
    # 이번에 보여 준 버튼마다 이 턴 상태를 기억해 둠 (나중에 눌러도 이어 가게)
    state["buttons"] = {**buttons, **{c["item_name"]: state for c in out["candidates"]}}
    _last_turn[login_id] = state
    return ChatResponse(answer=answer, judgement=judgement, candidates=candidates, sources=_sources(out, judgement))
