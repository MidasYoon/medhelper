import re

from agents.agent import agent, read_tool_results, turn_calls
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

# 다른 사람이 먹을 약인지, 질문에 나이가 있는지 (나이를 모르면 판정 전에 되물음)
OTHER_PERSON = re.compile(
    r"엄마|아빠|어머니|아버지|어머님|아버님|할머니|할아버지|아기|애기|아이|딸|아들|남편|아내|와이프|친구|동생|언니|오빠|누나|부모님|손자|손녀"
)
AGE = re.compile(r"\d+\s*(세|살|개월)|\d{4}\s*년생|생후")
# 판정 단계 → verdict
LEVEL_VERDICT = {level: verdict for verdict, level in VERDICT_LEVEL.items()}

# 답 끝에 붙일 안내 문장과, 붙이는 verdict
CLOSING = "정확한 복약 지도는 약사 또는 의사와 상담하세요."
CLOSING_VERDICTS = {"확정", "주의", "정보 없음", "설명"}


def _profile_line(login_id: str) -> str:
    # 메시지 첫 줄에 붙일 [내 정보: ...]
    p = get_profile(login_id)
    items = (["임신 중"] if p.pregnant else []) + list(p.conditions)
    if p.birth_year:
        items.append(f"{p.birth_year}년생")
    return f"[내 정보: {' · '.join(items) if items else '없음'}]"


def chat(req: ChatRequest, login_id: str) -> ChatResponse:
    # 입력 검증
    question = (req.message or "").strip()
    if not question:
        return ChatResponse(answer=EMPTY_ANSWER)
    if len(question) > MAX_LENGTH:
        return ChatResponse(answer=TOO_LONG_ANSWER)

    message = f"{_profile_line(login_id)}\n{question}"
    # 사용자별 대화 기록을 이어서 씀, Tool 반복 호출은 50단계까지
    config = {"configurable": {"thread_id": login_id}, "recursion_limit": 50}

    # 에이전트·Tool 결과 처리 중 오류가 나면 안내 문구로 응답
    try:
        result = agent.invoke({"messages": [{"role": "user", "content": message}]}, config)
        judgement, candidates, forced = read_tool_results(result["messages"])
        med = result["structured_response"]
        verdict, answer = med.verdict, med.explanation
        judged = {name for name, _ in turn_calls(result["messages"])} & {"check_dur", "search_by_symptom"}
        # 다른 사람 약인데 나이 없이 판정 · 약 찾기를 했으면 버리고 나이부터 물음
        if judged and OTHER_PERSON.search(question) and not AGE.search(question):
            verdict, answer, judgement, candidates = "추가 질문", AGE_ANSWER, None, []
        # Tool 결과와 다른 답이면 고정 문구로 바꿈 (나이를 되묻는 답은 그대로 둠)
        elif forced == "후보 선택" and verdict not in ("후보 선택", "추가 질문"):
            verdict, answer = "후보 선택", PICK_ANSWER if candidates else NAME_AGAIN_ANSWER
        elif forced == "설명" and verdict not in ("설명", "추가 질문"):
            verdict, answer = "설명", SYMPTOM_ANSWER if candidates else SYMPTOM_NONE_ANSWER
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

    return ChatResponse(answer=answer, judgement=judgement, candidates=candidates, sources=med.sources)
