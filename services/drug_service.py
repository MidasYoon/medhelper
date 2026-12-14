from sqlalchemy.orm import Session

from schemas.drug_schema import DrugDetail, DrugSearchResponse


def search(q: str, db: Session) -> DrugSearchResponse:
    # TODO(A): 이름 교정 모듈(B 의 name_resolver)로 후보 찾기 + search_logs 기록
    return DrugSearchResponse(status="fail")


def detail(item_seq: str, db: Session) -> DrugDetail | None:
    # TODO(A): products, product_ingredients, product_dur → dur_rules, drug_texts 조회
    #   has_easy = 0 이면 notice = "쉬운 설명 데이터가 없는 처방의약품입니다"
    return None
