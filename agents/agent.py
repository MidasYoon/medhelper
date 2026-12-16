import json

from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from agents.prompts import make_prompt, MedAnswer
from core.llm import get_llm
from schemas.chat_schema import Candidate, Finding, Judgement
from tools.drug_tools import find_drug, check_dur, check_daily_dose, get_permit_text
from tools.search_tools import search_drug_info, search_by_symptom


DRUG_TOOLS = [find_drug, check_dur, check_daily_dose, get_permit_text]
SEARCH_TOOLS = [search_drug_info, search_by_symptom]


# 대화 기록은 서버 메모리에만 둠 (건강 정보를 DB에 남기지 않음, D-17)
checkpointer = InMemorySaver()

# 판정 근거까지 답에 담으려면 512 토큰으로는 부족
agent = create_agent(
    model=get_llm(max_token=2048),
    tools=DRUG_TOOLS + SEARCH_TOOLS,
    system_prompt=make_prompt(),
    middleware=[
        SummarizationMiddleware(
            model=get_llm(), trigger=("messages", 40), keep=("messages", 20)
        )
    ],
    response_format=MedAnswer,
    checkpointer=checkpointer,
)


def _level(findings: list[Finding]) -> str:
    # 하나라도 confirmed 면 confirmed, 아니면 caution, 없으면 unknown
    if any(f.level == "confirmed" for f in findings):
        return "confirmed"
    if any(f.level == "caution" for f in findings):
        return "caution"
    return "unknown"


def read_tool_results(messages: list) -> tuple[Judgement | None, list[Candidate]]:
    # 판정 카드와 후보 버튼은 LLM 답이 아니라 Tool 결과에서 꺼냄
    judgement = None
    dose_findings = None
    candidates = []
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            break  # 이번 턴 이전 메시지는 보지 않음
        if not isinstance(msg, ToolMessage):
            continue
        if msg.name == "check_dur" and judgement is None:
            judgement = Judgement(**json.loads(msg.text))
        elif msg.name == "check_daily_dose" and dose_findings is None:
            dose_findings = [Finding(**f) for f in json.loads(msg.text)["findings"]]
        elif msg.name in ("find_drug", "search_by_symptom"):
            found = json.loads(msg.text)
            if found["status"] == "candidates":
                # 거꾸로 읽으므로 마지막에 남는 게 이번 턴의 첫 번째 후보
                candidates = [Candidate(**c) for c in found["candidates"]]

    if judgement and dose_findings:
        judgement.findings += dose_findings
        judgement.level = _level(judgement.findings)
    return judgement, candidates
