from agents.agent import agent, read_tool_results
from schemas.chat_schema import ChatRequest, ChatResponse
from services.profile_service import get_profile
from services.verify import FIXED_ANSWER, verify

MAX_LENGTH = 500
EMPTY_ANSWER = "질문을 입력해 주세요."
TOO_LONG_ANSWER = f"질문이 너무 길어요. {MAX_LENGTH}자 이내로 입력해 주세요."
ERROR_ANSWER = "일시적인 오류로 답변하지 못했어요. 잠시 후 다시 시도해 주세요."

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
        judgement, candidates = read_tool_results(result["messages"])
        med = result["structured_response"]
        answer, judgement = verify(med.verdict, med.explanation, judgement)
        # 모델이 안내 문장을 빠뜨리면 붙임
        if med.verdict in CLOSING_VERDICTS and not answer.endswith(CLOSING) and answer != FIXED_ANSWER:
            answer = f"{answer} {CLOSING}"
    except Exception as e:
        print(f"[에이전트 오류] {type(e).__name__}: {e}")
        return ChatResponse(answer=ERROR_ANSWER)

    return ChatResponse(answer=answer, judgement=judgement, candidates=candidates, sources=med.sources)
