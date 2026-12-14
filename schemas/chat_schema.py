from typing import Literal

from pydantic import BaseModel, Field

# 판정 결과 JSON (세부 개발 계획서 8-2). 형식을 바꿀 때는 세 명이 합의한다.
# 실제 DB 컬럼명에 맞춰 item_code → item_seq 로 사용


class JudgeDrug(BaseModel):
    item_seq: str
    item_name: str
    otc_type: str | None = Field(None, description="일반 / 전문")


class Finding(BaseModel):
    type: Literal[
        "combination",
        "duplicate_ingredient",
        "efficacy_duplicate",
        "pregnancy",
        "age",
        "elderly",
        "daily_max",
        "interaction_text",
        "condition_text",
    ]
    ingredient: str | None = None
    source: str = Field(description="예: DUR 병용금기, e약은요 주의사항")
    detail: str
    quote: str | None = Field(None, description="RAG 근거일 때 인용문")
    chunk_id: str | None = Field(None, description="RAG 근거일 때 item_seq:section")


class ProfileApplied(BaseModel):
    pregnant: bool = False
    conditions: list[str] = Field(default_factory=list)
    age_group: str | None = None


class Judgement(BaseModel):
    level: Literal["confirmed", "caution", "unknown"]
    title: str = Field(description="예: 함께 복용하지 마세요")
    drugs: list[JudgeDrug] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    profile_applied: ProfileApplied = Field(default_factory=ProfileApplied)
    supplement_warnings: list[str] = Field(default_factory=list)
    data_as_of: str = "2026-12-13"


class Candidate(BaseModel):
    item_seq: str
    item_name: str
    score: float | None = None


class ChatRequest(BaseModel):
    message: str = Field(description="예: 타이레놀이랑 판콜에이 같이 먹어도 돼?")
    username: str = Field("guest", description="thread_id 로 사용. 로그인 아이디")


class ChatResponse(BaseModel):
    answer: str
    judgement: Judgement | None = None
    candidates: list[Candidate] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
