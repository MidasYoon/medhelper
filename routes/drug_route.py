from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database.connection import get_db
from schemas.drug_schema import DrugDetail, DrugSearchResponse
from services import drug_service, profile_service
from services.auth_service import GUEST_ID, get_login_id

drug_router = APIRouter(tags=["Drugs"])

DbSession = Annotated[Session, Depends(get_db)]


# 화면용 조회 API (LLM 거치지 않음)
@drug_router.get("/search")
def search(q: str, db: DbSession) -> DrugSearchResponse:
    """약 이름 검색. 정확 일치면 exact, 아니면 후보 목록"""
    return drug_service.search(q, db)


@drug_router.get("/{item_seq}")
def detail(item_seq: str, db: DbSession, login_id: str = Depends(get_login_id)) -> DrugDetail:
    """약 상세: 허가정보, 성분, DUR 주의, e약은요(없으면 허가 원문). 로그인했으면 내 정보 기준 강조"""
    profile = None if login_id == GUEST_ID else profile_service.get_profile(login_id)
    result = drug_service.detail(item_seq, db, profile)
    if not result:
        raise HTTPException(404, f"{item_seq} 품목은 없습니다")
    return result
