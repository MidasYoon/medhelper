from fastapi import APIRouter

from schemas.chat_schema import ChatRequest, ChatResponse
from services import chat_service

chat_router = APIRouter(tags=["Chat"])


# LLM, DB 호출이 동기라 def 로 작성 (스레드풀에서 실행됨)
@chat_router.post("")
def chat(req: ChatRequest) -> ChatResponse:
    """질문 전송. answer(문장), judgement(판정 JSON), candidates(이름 후보), sources 반환"""
    return chat_service.chat(req)
