import json

from langchain_core.tools import tool

from database.connection import SessionLocal
from rag import retriever

SYMPTOM_SEARCH_K = 10  # 효능 글에서 찾을 수 (4-6)
SYMPTOM_MAX_CANDIDATES = 3  # 후보 버튼 최대 수 (D-28)

SECTION_KO = {
    "efcy": "효능",
    "use_method": "사용법",
    "atpn_warn": "경고",
    "atpn": "주의사항",
    "intrc": "상호작용",
    "se": "부작용",
    "deposit": "보관법",
}


def _body(text: str) -> str:
    # "[약 이름] 섹션: 본문" → 본문
    return text.split("] ", 1)[-1].split(": ", 1)[-1]


@tool
def search_drug_info(query: str, item_seq: str | None = None) -> str:
    """e약은요(일반의약품 쉬운 설명)에서 복용법·주의사항·상호작용·부작용·보관법 문장을 찾는다.
    설명을 물었을 때, 또는 개수 없이 하루 최대량을 물었을 때 부른다. 먹어도 되는지, 같이 먹어도 되는지만 물으면 부르지 않는다.
    find_drug 로 확정한 약이면 그 item_seq 를 함께 넘긴다.
    결과 문장만 근거로 설명한다. 근거가 없으면 "관련 설명을 찾지 못했어요."를 돌려준다."""
    print("[TOOL 호출] search_drug_info")
    results = retriever.search(query, item_seq=item_seq)
    if not results:
        return "관련 설명을 찾지 못했어요."
    # [근거1] (0.83) 약 이름 · 섹션: 본문
    return "\n".join(
        f"[근거{i}] ({r['score']:.2f}) {r['item_name']} · {SECTION_KO[r['section']]}: {_body(r['text'])}"
        for i, r in enumerate(results, start=1)
    )


@tool
def search_by_symptom(
    symptom: str,
    pregnant: bool = False,
    birth_year: int | None = None,
    conditions: list[str] = [],
) -> str:
    """증상으로 일반의약품을 찾을 때 부른다. 약 이름이 없으니 find_drug 는 부르지 않는다.
    진단(무슨 병인지)이나 용량 변경 질문에는 부르지 않는다.
    symptom 에는 증상 단어만 넣는다 (예: 발열, 두통, 속쓰림, 콧물, 기침).
    pregnant, birth_year, conditions 는 check_dur 와 같은 규칙으로 약을 먹을 사람 기준으로 넘긴다.
    효능에 이 증상이 적힌 일반의약품 후보를 3개까지 돌려준다. 확정 판정이 나온 약은 빼고, level·title 은 그대로 쓴다."""
    print("[TOOL 호출] search_by_symptom")
    # judge_service 는 아직 🅱 브랜치에만 있어서, Tool 을 부를 때만 불러옴
    from services import judge_service as judge

    # 효능 글 문장 모양에 맞춤 (12-16 실험: Rerank 1위 점수 약 5배)
    results = retriever.search(f"{symptom}에 사용합니다", section="efcy", k=SYMPTOM_SEARCH_K)

    # 같은 item_seq 는 하나만 (점수 순 유지)
    seen, found = set(), []
    for r in results:
        if r["item_seq"] not in seen:
            seen.add(r["item_seq"])
            found.append(r)

    kept, excluded = [], 0
    with SessionLocal() as db:
        # 약끼리 병용 판정이 섞이지 않게 약마다 따로 판정
        for r in found:
            judgement = judge.check_dur([r["item_seq"]], pregnant, birth_year, conditions, db)
            if judgement["level"] == "confirmed":
                excluded += 1
                continue
            kept.append(
                {
                    "item_seq": r["item_seq"],
                    "item_name": r["item_name"],
                    "score": r["score"],
                    "level": judgement["level"],
                    "title": judgement["title"],
                }
            )

    candidates = kept[:SYMPTOM_MAX_CANDIDATES]
    notices = []
    if not found:
        notices.append("이 증상으로 찾은 일반의약품이 없어요.")
    elif not kept:
        notices.append("내 정보 기준으로 확인된 약이 없어요.")
    elif excluded:
        notices.append(f"내 정보 기준으로 확정 판정이 나온 약 {excluded}개는 뺐어요.")

    return json.dumps(
        {
            "status": "candidates" if candidates else "none",
            "candidates": candidates,
            "excluded": excluded,
            "notices": notices,
        },
        ensure_ascii=False,
    )
