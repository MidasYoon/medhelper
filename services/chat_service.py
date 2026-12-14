from schemas.chat_schema import ChatRequest, ChatResponse, Judgement, ProfileApplied
from services.profile_service import get_profile


def _profile_line(username: str) -> str:
    # 메시지 첫 줄에 붙일 [내 정보: ...] (계획서 9-2, 회의록 에이전트의 [오늘 날짜] 방식)
    p = get_profile(username)
    items = (["임신 중"] if p.pregnant else []) + list(p.conditions)
    if p.age_group:
        items.append(p.age_group)
    return f"[내 정보: {' · '.join(items) if items else '없음'}]"


def chat(req: ChatRequest) -> ChatResponse:
    message = f"{_profile_line(req.username)}\n{req.message}"
    p = get_profile(req.username)
    profile_applied = ProfileApplied(
        pregnant=p.pregnant, conditions=list(p.conditions), age_group=p.age_group
    )

    # TODO(C): agents/med_agent.py 의 agent.invoke() 로 교체
    #   config = {"configurable": {"thread_id": req.username}}
    #   result = agent.invoke({"messages": [{"role": "user", "content": message}]}, config)
    #   answer = result["structured_response"] → verify() → search_logs 기록
    return ChatResponse(
        answer=f"(에이전트 연결 전 임시 응답) {message}",
        judgement=Judgement(
            level="unknown",
            title="공식 데이터에서 확인되지 않음",
            profile_applied=profile_applied,
        ),
    )
