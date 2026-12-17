import re
from datetime import date

from agents.agent import agent, read_tool_results, symptom_notes, turn_calls
from schemas.chat_schema import ChatRequest, ChatResponse
from services.profile_service import get_profile
from services.verify import FIXED_ANSWER, VERDICT_LEVEL, verify

MAX_LENGTH = 500
EMPTY_ANSWER = "질문을 입력해 주세요."
TOO_LONG_ANSWER = f"질문이 너무 길어요. {MAX_LENGTH}자 이내로 입력해 주세요."
ERROR_ANSWER = "일시적인 오류로 답변하지 못했어요. 잠시 후 다시 시도해 주세요."

# LLM 답을 Tool 결과에 맞춰 바꿀 때 쓰는 고정 문구
PICK_ANSWER = "같은 이름의 약이 여러 개이거나 이름이 정확하지 않아요. 아래에서 드실 약을 골라 주세요."
NAME_AGAIN_ANSWER = "약 이름을 찾지 못했어요. 약 이름을 다시 정확히 알려 주세요."
SYMPTOM_ANSWER = "효능에 이 증상이 적힌 일반의약품이에요. 드실 약을 고르면 내 정보로 확인해 드릴게요."
SYMPTOM_NONE_ANSWER = "조건에 맞는 일반의약품을 찾지 못했어요."
AGE_ANSWER = "드실 분이 몇 살인가요?"
PICK_AGAIN_ANSWER = "고른 약을 확인하지 못했어요. 아래에서 다시 한 번 골라 주세요."

# 후보 버튼을 누르면 LLM 에 이렇게 바꿔서 보냄
PICKED_MESSAGE = "고른 약: {name}\n이 약으로 find_drug를 부르고, 이전 대화의 원래 질문을 이어서 처리해 주세요."

# 다른 사람이 먹을 약인지, 질문에 나이가 있는지 (나이를 모르면 판정 전에 되물음)
OTHER_PERSON = re.compile(
    r"엄마|아빠|어머니|아버지|어머님|아버님|할머니|할아버지|아기|애기|아이|딸|아들|남편|아내|와이프|친구|동생|언니|오빠|누나|부모님|손자|손녀"
)
AGE = re.compile(r"\d+\s*(세|살|개월)|\d{4}\s*년생|생후")
# 가족 단어가 있어도 본인이 먹는 약인 경우 (예: 엄마가 사 온 약 내가 먹어도 돼?)
SELF = re.compile(r"내가|제가|나는|저는|나도|저도")
OTHER_PROFILE_LINE = "[내 정보: 다른 사람이 먹을 약이라 쓰지 않음]"
# 나이를 출생연도로 바꿀 때 (LLM 이 계산하지 않게 코드가 계산함)
AGE_YEARS = re.compile(r"(\d+)\s*(세|살)")
AGE_MONTHS = re.compile(r"(\d+)\s*개월")
# 판정 단계 → verdict
LEVEL_VERDICT = {level: verdict for verdict, level in VERDICT_LEVEL.items()}

# 답 끝에 붙일 안내 문장과, 붙이는 verdict
CLOSING = "정확한 복약 지도는 약사 또는 의사와 상담하세요."
CLOSING_VERDICTS = {"확정", "주의", "정보 없음", "설명"}

# 직전 턴의 후보 · 다른 사람 약이었는지 · 나이를 되물었는지 (서버 메모리에만 둠)
_last_turn: dict[str, dict] = {}


def _profile_line(login_id: str) -> str:
    # 메시지 첫 줄에 붙일 [내 정보: ...]
    p = get_profile(login_id)
    items = (["임신 중"] if p.pregnant else []) + list(p.conditions)
    if p.birth_year:
        items.append(f"{p.birth_year}년생")
    return f"[내 정보: {' · '.join(items) if items else '없음'}]"


def _age_line(question: str) -> str:
    # 질문에 나온 나이를 출생연도로 바꾼 줄, 예: [나이: 80세 = 1946년생]
    year = date.today().year
    items = [f"{m.group(0)} = {year - int(m.group(1))}년생" for m in AGE_YEARS.finditer(question)]
    items += [f"{m.group(0)} = {year - int(m.group(1)) // 12}년생" for m in AGE_MONTHS.finditer(question)]
    return f"[나이: {' · '.join(items)}]\n" if items else ""


def chat(req: ChatRequest, login_id: str) -> ChatResponse:
    # 입력 검증
    question = (req.message or "").strip()
    if not question:
        return ChatResponse(answer=EMPTY_ANSWER)
    if len(question) > MAX_LENGTH:
        return ChatResponse(answer=TOO_LONG_ANSWER)

    # 후보 버튼으로 고른 약이면 원래 질문을 이어서 하라고 분명하게 바꿔 보냄
    prev = _last_turn.get(login_id, {})
    last = prev.get("candidates", [])
    picked = question in [c.item_name for c in last]
    text = PICKED_MESSAGE.format(name=question) if picked else question
    # 다른 사람 약이면 내 정보를 보내지 않음 (버튼 · 나이 답처럼 이어지는 턴은 앞 턴을 따름)
    other = bool(OTHER_PERSON.search(question)) and not SELF.search(question)
    if (picked or prev.get("asked_age")) and prev.get("other"):
        other = True
    profile_line = OTHER_PROFILE_LINE if other else _profile_line(login_id)
    message = f"{profile_line}\n{_age_line(question)}{text}"
    # 사용자별 대화 기록을 이어서 씀, Tool 반복 호출은 50단계까지
    config = {"configurable": {"thread_id": login_id}, "recursion_limit": 50}

    # 에이전트·Tool 결과 처리 중 오류가 나면 안내 문구로 응답
    try:
        result = agent.invoke({"messages": [{"role": "user", "content": message}]}, config)
        judgement, candidates, forced = read_tool_results(result["messages"])
        med = result["structured_response"]
        verdict, answer = med.verdict, med.explanation
        called = {name for name, _ in turn_calls(result["messages"])}
        judged = called & {"check_dur", "search_by_symptom"}
        # 후보를 골랐는데 그 약을 확인하지 않았으면 같은 후보로 다시 고르게 함
        if picked and "find_drug" not in called:
            verdict, answer, judgement, candidates = "후보 선택", PICK_AGAIN_ANSWER, None, last
        # 다른 사람 약인데 나이 없이 판정 · 약 찾기를 했으면 버리고 나이부터 물음
        elif judged and OTHER_PERSON.search(question) and not AGE.search(question):
            verdict, answer, judgement, candidates = "추가 질문", AGE_ANSWER, None, []
        # Tool 결과와 다른 답이면 고정 문구로 바꿈 (나이를 되묻는 답은 그대로 둠)
        elif forced == "후보 선택" and verdict not in ("후보 선택", "추가 질문"):
            verdict, answer = "후보 선택", PICK_ANSWER if candidates else NAME_AGAIN_ANSWER
        # 증상으로 찾은 약은 LLM 이 결과를 잘못 말할 수 있어 항상 고정 문구 + Tool 의 주의 · 안내
        elif forced == "설명" and verdict != "추가 질문":
            notes = symptom_notes(result["messages"])
            if candidates:
                answer = " ".join([SYMPTOM_ANSWER] + notes)
            else:
                answer = " ".join(notes) or SYMPTOM_NONE_ANSWER
            verdict = "설명"
        # check_dur 를 불러 놓고 설명으로 답하면 판정 단계로 바꾸고 판정 카드를 보여 줌
        elif judgement is not None and verdict == "설명":
            verdict, answer = LEVEL_VERDICT[judgement.level], FIXED_ANSWER
        answer, judgement = verify(verdict, answer, judgement)
        # 모델이 안내 문장을 빠뜨리면 붙임
        if verdict in CLOSING_VERDICTS and not answer.endswith(CLOSING) and answer != FIXED_ANSWER:
            answer = f"{answer} {CLOSING}"
    except Exception as e:
        print(f"[에이전트 오류] {type(e).__name__}: {e}")
        return ChatResponse(answer=ERROR_ANSWER)

    _last_turn[login_id] = {"candidates": candidates, "other": other, "asked_age": answer == AGE_ANSWER}
    return ChatResponse(answer=answer, judgement=judgement, candidates=candidates, sources=med.sources)
