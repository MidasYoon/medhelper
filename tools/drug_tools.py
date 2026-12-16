import json

from langchain_core.tools import tool
from pydantic import BaseModel, Field
from database.connection import SessionLocal 
from services.name_resolver import resolve_drug
from services import judge_service as judge
from database.drug_db import get_drug_texts

# 판정 로직 구현 전까지 임시 결과 반환
_SAMPLE_FIND = {
    "status": "exact",
    "item_seq": "202106092",
    "item_name": "타이레놀정500밀리그람(아세트아미노펜)",
    "candidates": [],
}

# 판콜에이내복액 + 타이레놀정500, 고혈압
_SAMPLE_JUDGEMENT = {
    "level": "confirmed",
    "title": "함께 복용하지 마세요",
    "drugs": [
        {"item_seq": "196800036", "item_name": "판콜에이내복액", "otc_type": "일반의약품", "has_easy": True},
        {"item_seq": "202106092", "item_name": "타이레놀정500밀리그람(아세트아미노펜)", "otc_type": "일반의약품", "has_easy": True},
    ],
    "findings": [
        {"type": "duplicate_ingredient", "level": "confirmed", "item_seqs": ["196800036", "202106092"],
         "ingredient": "아세트아미노펜", "source": "허가정보 성분",
         "detail": "두 약 모두 아세트아미노펜이 들어 있어요. 같은 성분을 겹쳐 먹게 돼요."},
        {"type": "condition_text", "level": "caution", "item_seqs": ["196800036"],
         "source": "e약은요 주의사항",
         "detail": "판콜에이내복액 주의사항에 '고혈압'이 나와요.",
         "quote": "…갑상선질환, 당뇨병, 고혈압, 위십이지장궤양…", "chunk_id": "196800036:atpn"},
    ],
    "profile_applied": {"pregnant": False, "conditions": ["고혈압"], "birth_year": None},
    "notices": ["나이 정보가 없어 연령 금기는 확인하지 않았어요."],
    "supplement_warnings": [],
    "data_as_of": "2026-12-13",
}

_SAMPLE_DAILY_DOSE = {
    "findings": [],
    "results": [{"ingredient": "아세트아미노펜", "total_mg": 3900, "max_mg": 4000,
                 "exceeded": False, "basis": "DUR 용량주의"}],
    "notices": ["구아이페네신: 함량 정보가 없어 계산하지 못했어요."],
}


class DoseItem(BaseModel):
    item_seq: str = Field(description="품목기준코드")
    per_dose: float = Field(description="1회에 먹는 개수 (정·캡슐·병·포)")
    times_per_day: int = Field(description="하루 횟수")


@tool
def find_drug(name: str) -> str:
    """사용자가 말한 약 이름 하나를 품목(item_seq)으로 확정한다.
    약 이름이 나오면 판정이든 설명이든 다른 Tool보다 먼저 부른다. 이미 확정한 약은 다시 부르지 않는다.
    status 가 exact 인 약만 쓴다. candidates 이면 후보가 1개여도 판정·설명하지 말고 후보를 물어보고,
    fail 이면 약 이름을 다시 물어본다."""
    print("[TOOL 호출] find_drug")
    with SessionLocal() as db:
        drug = resolve_drug(name, db)
    return json.dumps(drug, ensure_ascii=False)


@tool
def check_dur(
    item_seqs: list[str],
    pregnant: bool = False,
    birth_year: int | None = None,
    conditions: list[str] = [],
) -> str:
    """약을 먹어도 되는지, 같이 먹어도 되는지 DB로 판정한다. 판정 질문이면 약이 하나여도 부른다.
    확정한 약 전체의 item_seq 를 모아 한 번만 부른다.
    병용금기, 같은 성분 중복, 효능군 중복, 임부·연령·노인·투여기간 주의, 지병 관련 주의를 본다.
    pregnant, birth_year, conditions 는 약을 먹을 사람 기준이다.
    본인이면 메시지 첫 줄 [내 정보: …]를, 다른 사람이면 질문에 나온 정보만 넘긴다.
    다른 사람인데 질문에 없으면 pregnant=false, conditions 는 빈 목록으로 둔다.
    다른 사람인데 나이를 모르면 부르지 말고 먼저 나이를 물어본다.
    birth_year 는 나이만 알면 올해 - 나이, 1살 미만이면 올해로 넘긴다.
    conditions 는 고혈압, 당뇨, 간질환, 신장질환, 위장질환, 천식, 심장질환, 갑상선질환 중에서만 넣는다.
    결과는 판정 JSON 이며 title, detail 문구는 바꾸지 않고 그대로 쓴다."""
    print("[TOOL 호출] check_dur")
    # TODO: judge.check_dur() 연결
    with SessionLocal() as db:
        result = judge.check_dur(item_seqs, pregnant, birth_year, conditions, db)
    return json.dumps(result, ensure_ascii=False)


@tool
def check_daily_dose(doses: list[DoseItem]) -> str:
    """약마다 1회 개수와 하루 횟수를 받아, 겹치는 성분의 하루 합산량이 최대량을 넘는지 계산한다.
    사용자가 개수·횟수를 말했을 때만 부른다."""
    print("[TOOL 호출] check_daily_dose")
    # TODO: judge.check_daily_dose() 연결
    with SessionLocal() as db:
        result = judge.check_daily_dose(doses, db)
    return json.dumps(result, ensure_ascii=False)


@tool
def get_permit_text(item_seq: str, section: str) -> str:
    """허가 원문을 가져온다. search_drug_info 결과가 "관련 설명을 찾지 못했어요."이거나
    check_dur 결과에서 그 약의 has_easy 가 false 일 때만 부른다.
    section: efcy(효능) / use_method(용법) / atpn(주의사항, 일반의약품만. 전문의약품은 없음)"""
    print("[TOOL 호출] get_permit_text")
    # TODO: drug_texts 허가 원문 조회
    with SessionLocal() as db:
        body = get_drug_texts(item_seq, section, db)
        return body if body else "허가 원문에 이 항목이 없어요."
