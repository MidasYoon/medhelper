from langchain_core.tools import tool

# 검색 구현 전까지 임시 결과 반환
_SAMPLE_RESULT = (
    "[근거1] (0.83) 타이레놀정500밀리그람(아세트아미노펜) · 사용법: "
    "만 12세 이상 및 성인은 1회 1~2정씩 1일 3~4회 (4~6시간 마다) 필요시 복용합니다.\n"
    "[근거2] (0.71) 타이레놀정500밀리그람(아세트아미노펜) · 주의사항: "
    "매일 세 잔 이상 정기적으로 술을 마시는 사람이 이 약이나 다른 해열 진통제를 복용해야 할 경우 "
    "반드시 의사 또는 약사와 상의하십시오."
)


@tool
def search_drug_info(query: str, item_seq: str | None = None) -> str:
    """e약은요(일반의약품 쉬운 설명)에서 복용법·주의사항·상호작용·부작용·보관법 문장을 찾는다.
    설명을 물었을 때, 또는 개수 없이 하루 최대량을 물었을 때 부른다. 먹어도 되는지, 같이 먹어도 되는지만 물으면 부르지 않는다.
    find_drug 로 확정한 약이면 그 item_seq 를 함께 넘긴다.
    결과 문장만 근거로 설명한다. 근거가 없으면 "관련 설명을 찾지 못했어요."를 돌려준다."""
    print("[TOOL 호출] search_drug_info")
    # TODO: retriever.search() 연결
    return _SAMPLE_RESULT
