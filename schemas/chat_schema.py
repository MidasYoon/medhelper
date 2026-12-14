import os
from typing import Literal

from pydantic import BaseModel, Field

# 판정 결과


class JudgeDrug(BaseModel):
    item_seq: str
    item_name: str
    otc_type: str | None = Field(None, description="일반의약품 / 전문의약품")
    has_easy: bool = Field(False, description="false 면 처방약 안내 문구를 띄움")


class Finding(BaseModel):
    type: Literal[
        "combination",  # 병용금기
        "duplicate_ingredient",  # 같은 성분 중복
        "efficacy_duplicate",  # 효능군 중복
        "pregnancy",  # 임부금기
        "age",  # 특정연령대금기
        "elderly",  # 노인주의
        "duration",  # 투여기간주의
        "daily_max",  # 하루 최대량 초과
        "interaction_text",  # 글에 상대 약 성분이 나옴
        "condition_text",  # 글에 내 지병이 나옴
    ]
    level: Literal["confirmed", "caution"] = Field(description="이 근거 하나의 단계")
    item_seqs: list[str] = Field(description="어느 약(들)에 대한 근거인지")
    ingredient: str | None = None
    grade: str | None = Field(None, description="임부금기 1등급 / 2등급")
    source: str = Field(description="예: DUR 병용금기, e약은요 주의사항")
    detail: str
    quote: str | None = Field(None, description="글 검색 근거일 때 인용문")
    chunk_id: str | None = Field(None, description="글 근거일 때 item_seq:section")


class ProfileApplied(BaseModel):
    pregnant: bool = False
    conditions: list[str] = Field(default_factory=list)
    birth_year: int | None = None


class Judgement(BaseModel):
    level: Literal["confirmed", "caution", "unknown"]
    title: str = Field(description="예: 함께 복용하지 마세요")
    drugs: list[JudgeDrug] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    profile_applied: ProfileApplied = Field(default_factory=ProfileApplied)
    notices: list[str] = Field(
        default_factory=list, description="처방약 안내, 나이 정보 없음 같은 고정 안내"
    )
    supplement_warnings: list[str] = Field(
        default_factory=list, description="확장용. 이번에는 항상 빈 목록"
    )
    data_as_of: str = Field(default_factory=lambda: os.getenv("DATA_AS_OF", "2026-12-13"))


class Candidate(BaseModel):
    item_seq: str
    item_name: str
    score: float | None = None


class ChatRequest(BaseModel):
    message: str = Field(description="예: 타이레놀이랑 판콜에이 같이 먹어도 돼?")
    # TODO: 로그인 구현 후 토큰의 login_id 로 변경
    username: str = Field("guest", description="thread_id 로 사용. 로그인 아이디")


class ChatResponse(BaseModel):
    answer: str
    judgement: Judgement | None = None
    candidates: list[Candidate] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
