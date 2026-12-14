from schemas.chat_schema import ChatRequest, ChatResponse, Judgement, ProfileApplied
from services.profile_service import get_profile


def _profile_line(username: str) -> str:
    # 메시지 첫 줄에 붙일 [내 정보: ...]
    p = get_profile(username)
    items = (["임신 중"] if p.pregnant else []) + list(p.conditions)
    if p.birth_year:
        items.append(f"{p.birth_year}년생")
    return f"[내 정보: {' · '.join(items) if items else '없음'}]"


def chat(req: ChatRequest) -> ChatResponse:
    message = f"{_profile_line(req.username)}\n{req.message}"
    p = get_profile(req.username)
    profile_applied = ProfileApplied(
        pregnant=p.pregnant, conditions=list(p.conditions), birth_year=p.birth_year
    )

    # TODO: 에이전트 연결
    return ChatResponse(
        answer=f"(에이전트 연결 전 임시 응답) {message}",
        judgement=Judgement(
            level="unknown",
            title="공식 데이터에서 확인되지 않음",
            profile_applied=profile_applied,
        ),
    )
