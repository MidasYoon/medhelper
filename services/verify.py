from schemas.chat_schema import Judgement

FIXED_ANSWER = "판정 결과를 확인해 주세요. 자세한 내용은 약사와 상담하세요."
# 판정 카드를 같이 보여 줄 때
CARD_ANSWER = "위 판정 카드를 확인해 주세요. 자세한 내용은 약사와 상담하세요."

BANNED_WORDS = [
    "안전합니다", "안전해요", "안전한", "안전하게", "괜찮습니다", "괜찮아요", "문제없",
    "드셔도 됩니다", "드셔도 돼요", "복용하셔도 됩니다",
]

# verdict ↔ Judgement.level
VERDICT_LEVEL = {"확정": "confirmed", "주의": "caution", "정보 없음": "unknown"}


def verify(verdict: str, answer: str, judgement: Judgement | None) -> tuple[str, Judgement | None]:
    # 금지 표현
    if any(word in answer for word in BANNED_WORDS):
        answer = FIXED_ANSWER

    # 설명·후보 선택·추가 질문·범위 밖은 판정 카드 없음
    if verdict not in VERDICT_LEVEL:
        return answer, None

    # check_dur 를 안 불렀는데 판정을 말함
    if judgement is None:
        return FIXED_ANSWER, None

    # 판정과 답이 다르거나 금지 표현이 있었으면 카드만 보게 함
    if VERDICT_LEVEL[verdict] != judgement.level or answer == FIXED_ANSWER:
        return CARD_ANSWER, judgement

    return answer, judgement
