from typing import Literal

from pydantic import BaseModel, Field

from schemas.chat_schema import Candidate, Finding


class DrugSearchResponse(BaseModel):
    status: Literal["exact", "candidates", "fail"]
    item_seq: str | None = Field(None, description="exact 일 때 품목기준코드")
    item_name: str | None = Field(None, description="exact 일 때 제품명")
    candidates: list[Candidate] = Field(default_factory=list, description="최대 3개")


class Ingredient(BaseModel):
    mtral_code: str | None = None
    mtral_nm: str
    qnt: str | None = None
    unit: str | None = None


class DrugDetail(BaseModel):
    item_seq: str
    item_name: str
    entp_name: str | None = None
    otc_type: str | None = None
    has_easy: bool = False
    ingredients: list[Ingredient] = Field(default_factory=list)
    texts: dict[str, str] = Field(
        default_factory=dict, description="섹션명 → 본문 (easy 또는 permit)"
    )
    dur: list[Finding] = Field(
        default_factory=list, description="이 약 하나에 걸린 DUR. 판정 없이 정보로만 보여 줌"
    )
    highlights: list[str] = Field(
        default_factory=list, description="로그인 정보 기준 강조할 것"
    )
    notice: str | None = Field(None, description="처방약 안내 문구 등")
