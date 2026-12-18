import json

from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware, wrap_model_call
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from agents.prompts import make_prompt, MedAnswer
from core.llm import get_llm
from schemas.chat_schema import Candidate, Finding, Judgement
from tools.drug_tools import find_drug, check_dur, check_daily_dose, get_permit_text
from tools.search_tools import search_drug_info, search_by_symptom


DRUG_TOOLS = [find_drug, check_dur, check_daily_dose, get_permit_text]
SEARCH_TOOLS = [search_drug_info, search_by_symptom]

# 같은 Tool 을 같은 값으로 이만큼 부르면 그만 부르라고 알림
REPEAT_LIMIT = 3
STOP_REPEAT = "같은 Tool을 같은 값으로 여러 번 불렀어요. 더는 Tool을 부르지 말고 지금까지 받은 결과로만 답하세요."

# 한 턴에 한 번만 부르는 Tool
ONCE_TOOLS = {"check_dur", "search_by_symptom"}


def turn_calls(messages: list) -> list[tuple[str, str]]:
    # 이번 턴에 부른 Tool 이름과 값
    calls = []
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            break
        if isinstance(msg, AIMessage):
            calls += [(c["name"], json.dumps(c["args"], sort_keys=True, ensure_ascii=False)) for c in msg.tool_calls]
    return calls


def is_repeating(messages: list) -> bool:
    # 이번 턴에 같은 Tool 을 같은 값으로 REPEAT_LIMIT 번 이상 불렀는지
    calls = turn_calls(messages)
    return bool(calls) and max(calls.count(c) for c in calls) >= REPEAT_LIMIT


def used_once_tools(messages: list) -> set[str]:
    # 이번 턴에 이미 부른 ONCE_TOOLS
    return {name for name, _ in turn_calls(messages)} & ONCE_TOOLS


@wrap_model_call
def stop_repeat(request, handler):
    used = used_once_tools(request.messages)
    if used:
        # 한 번 부른 Tool 은 이번 턴에 다시 못 부르게 목록에서 뺌
        request = request.override(tools=[t for t in request.tools if getattr(t, "name", None) not in used])
    if is_repeating(request.messages):
        # Tool 을 모두 빼고 답만 하게 함, 안내는 이번 LLM 호출에만 붙임 (대화 기록에는 남지 않음)
        request = request.override(tools=[], messages=request.messages + [HumanMessage(STOP_REPEAT)])
    return handler(request)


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
        ),
        stop_repeat,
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


def read_tool_results(messages: list) -> tuple[Judgement | None, list[Candidate], str | None]:
    # 판정 카드와 후보 버튼은 LLM 답이 아니라 Tool 결과에서 꺼냄
    # 세 번째 값은 LLM 답 대신 써야 할 verdict (후보 선택 / 설명), 없으면 None
    judgement = None
    dose_findings = None
    pick_candidates = None
    symptom_candidates = None
    earliest = None  # 이번 턴에 먼저 나온 쪽 (find_drug 후보 / search_by_symptom)
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            break  # 이번 턴 이전 메시지는 보지 않음
        if not isinstance(msg, ToolMessage):
            continue
        if msg.name == "check_dur" and judgement is None:
            judgement = Judgement(**json.loads(msg.text))
        elif msg.name == "check_daily_dose" and dose_findings is None:
            dose_findings = [Finding(**f) for f in json.loads(msg.text)["findings"]]
        elif msg.name == "find_drug":
            found = json.loads(msg.text)
            if found["status"] != "exact":
                # 거꾸로 읽으므로 마지막에 남는 게 이번 턴의 첫 번째 후보 (fail 이면 빈 목록)
                pick_candidates = [Candidate(**c) for c in found["candidates"]]
                earliest = "find_drug"
        elif msg.name == "search_by_symptom":
            found = json.loads(msg.text)
            symptom_candidates = [Candidate(**c) for c in found["candidates"]]
            earliest = "search_by_symptom"

    # 증상 찾기가 먼저면 그 뒤에 LLM 이 마음대로 고른 약(find_drug)은 무시함
    if symptom_candidates is not None and earliest == "search_by_symptom":
        return None, symptom_candidates, "설명"
    # 확정 안 된 약이 있으면 LLM 이 후보를 골라 판정했어도 버리고 먼저 물어봄
    if pick_candidates is not None:
        return None, pick_candidates, "후보 선택"
    # 증상으로 찾은 약은 사용자가 고르기 전이라 판정 카드를 보여 주지 않음
    if symptom_candidates is not None:
        return None, symptom_candidates, "설명"

    if judgement and dose_findings:
        judgement.findings += dose_findings
        judgement.level = _level(judgement.findings)
    return judgement, [], None


def symptom_notes(messages: list) -> list[str]:
    # 이번 턴 증상 찾기 결과의 주의 약(title 그대로)과 안내 문구
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            break
        if isinstance(msg, ToolMessage) and msg.name == "search_by_symptom":
            found = json.loads(msg.text)
            cautions = [f"{c['item_name']}: {c['title']}" for c in found["candidates"] if c.get("level") == "caution"]
            return cautions + found.get("notices", [])
    return []


def confirmed_items(messages: list) -> list[str]:
    # 이번 턴에 find_drug 로 확정(exact)한 약의 item_seq, 부른 순서대로
    items = []
    for msg in messages:
        if isinstance(msg, HumanMessage):
            items = []  # 이번 턴만
        elif isinstance(msg, ToolMessage) and msg.name == "find_drug":
            found = json.loads(msg.text)
            if found["status"] == "exact" and found["item_seq"] not in items:
                items.append(found["item_seq"])
    return items
