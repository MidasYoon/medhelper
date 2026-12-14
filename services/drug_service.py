from sqlalchemy.orm import Session

from schemas.drug_schema import DrugDetail, DrugSearchResponse


def search(q: str, db: Session) -> DrugSearchResponse:
    # TODO: 약 이름 후보 찾기
    return DrugSearchResponse(status="fail")


def detail(item_seq: str, db: Session) -> DrugDetail | None:
    # TODO: 약 상세 조회
    return None
