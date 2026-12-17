"""에이전트 결과 처리 테스트 (03_spec 9-4, 12장)

pytest tests/test_agent.py -v
python tests/test_agent.py

LLM · DB 없이 가짜 메시지로 돌림. 실제 LLM 으로 보는 평가는 eval/agent_eval.py
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage  # noqa: E402

from agents.agent import is_repeating, read_tool_results  # noqa: E402
from agents.prompts import MedAnswer  # noqa: E402
from schemas.chat_schema import ChatRequest  # noqa: E402
from services import chat_service  # noqa: E402

_CANDIDATES = [
    {"item_seq": "202106092", "item_name": "타이레놀정500밀리그람(아세트아미노펜)", "score": 0.9},
    {"item_seq": "202200407", "item_name": "타이레놀8시간이알서방정(아세트아미노펜)", "score": 0.8},
]
_JUDGEMENT = {"level": "confirmed", "title": "함께 복용하지 마세요"}


def _tool(name, data):
    return ToolMessage(json.dumps(data, ensure_ascii=False), name=name, tool_call_id=name)


def _call(name, args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": name}])


def test_candidates_block_judgement():
    # 후보가 나왔는데 LLM 이 하나를 골라 check_dur 를 불러도 판정 카드는 버림
    messages = [
        HumanMessage("타이레놀 먹어도 돼?"),
        _tool("find_drug", {"status": "candidates", "candidates": _CANDIDATES}),
        _tool("check_dur", _JUDGEMENT),
    ]
    judgement, candidates, forced = read_tool_results(messages)
    assert judgement is None
    assert forced == "후보 선택"
    assert [c.item_seq for c in candidates] == ["202106092", "202200407"]


def test_first_candidates_win():
    # 확인할 약이 여러 개면 이번 턴의 첫 번째 약 후보를 버튼으로
    messages = [
        HumanMessage("타이레놀이랑 게보린 같이 먹어도 돼?"),
        _tool("find_drug", {"status": "candidates", "candidates": _CANDIDATES}),
        _tool("find_drug", {"status": "candidates", "candidates": [{"item_seq": "1", "item_name": "게보린정"}]}),
    ]
    _, candidates, _ = read_tool_results(messages)
    assert candidates[0].item_seq == "202106092"


def test_fail_asks_name_again():
    messages = [
        HumanMessage("감기약 ABC123 먹어도 돼?"),
        _tool("find_drug", {"status": "fail", "candidates": []}),
        _tool("check_dur", _JUDGEMENT),
    ]
    judgement, candidates, forced = read_tool_results(messages)
    assert (judgement, candidates, forced) == (None, [], "후보 선택")


def test_symptom_blocks_judgement():
    # 증상으로 찾은 약은 고르기 전이라 판정 카드를 보여 주지 않음
    messages = [
        HumanMessage("열나는데 무슨 약 먹어?"),
        _tool("search_by_symptom", {"status": "candidates", "candidates": _CANDIDATES}),
        _tool("check_dur", _JUDGEMENT),
    ]
    judgement, candidates, forced = read_tool_results(messages)
    assert judgement is None
    assert forced == "설명"
    assert len(candidates) == 2


def test_exact_keeps_judgement():
    messages = [
        HumanMessage("타이레놀정500밀리그람(아세트아미노펜) 먹어도 돼?"),
        _tool("find_drug", {"status": "exact", "item_seq": "202106092", "candidates": []}),
        _tool("check_dur", _JUDGEMENT),
    ]
    judgement, candidates, forced = read_tool_results(messages)
    assert judgement.level == "confirmed"
    assert (candidates, forced) == ([], None)


def test_only_this_turn():
    # 앞 턴의 후보는 보지 않음 (후보를 고른 뒤 판정하는 턴)
    messages = [
        HumanMessage("타이레놀 먹어도 돼?"),
        _tool("find_drug", {"status": "candidates", "candidates": _CANDIDATES}),
        HumanMessage("타이레놀정500밀리그람(아세트아미노펜)"),
        _tool("find_drug", {"status": "exact", "item_seq": "202106092", "candidates": []}),
        _tool("check_dur", _JUDGEMENT),
    ]
    judgement, _, forced = read_tool_results(messages)
    assert judgement is not None
    assert forced is None


def test_repeat_same_call():
    args = {"name": "와파린"}
    messages = [HumanMessage("와파린 먹어도 돼?")] + [_call("find_drug", args)] * 3
    assert is_repeating(messages)


def test_repeat_not_counted():
    # 값이 다르거나 2번까지는 반복이 아님
    messages = [
        HumanMessage("타이레놀이랑 판콜에이 같이 먹어도 돼?"),
        _call("find_drug", {"name": "타이레놀"}),
        _call("find_drug", {"name": "판콜에이"}),
        _call("find_drug", {"name": "타이레놀"}),
    ]
    assert not is_repeating(messages)


def test_repeat_only_this_turn():
    args = {"name": "와파린"}
    messages = [HumanMessage("앞 질문")] + [_call("find_drug", args)] * 3 + [HumanMessage("다음 질문")]
    assert not is_repeating(messages)


class _FakeAgent:
    # agent.invoke 대신 정해 둔 메시지와 MedAnswer 를 돌려줌
    def __init__(self, tool_messages, med):
        self.tool_messages = tool_messages
        self.med = med

    def invoke(self, inputs, config):
        human = HumanMessage(inputs["messages"][0]["content"])
        return {"messages": [human] + self.tool_messages, "structured_response": self.med}


def _chat(tool_messages, med):
    original = chat_service.agent
    chat_service.agent = _FakeAgent(tool_messages, med)
    try:
        return chat_service.chat(ChatRequest(message="질문"), "guest")
    finally:
        chat_service.agent = original


def test_chat_replaces_judgement_answer():
    # LLM 이 후보 하나로 판정해 답해도 사용자에게는 후보 선택으로 감
    med = MedAnswer(verdict="확정", findings=["함께 복용하지 마세요"], explanation="함께 복용하지 마세요.")
    res = _chat(
        [_tool("find_drug", {"status": "candidates", "candidates": _CANDIDATES}), _tool("check_dur", _JUDGEMENT)],
        med,
    )
    assert res.answer == chat_service.PICK_ANSWER
    assert res.judgement is None
    assert len(res.candidates) == 2


def test_chat_keeps_pick_answer():
    # LLM 이 스스로 후보를 물었으면 그 문장을 그대로 씀
    med = MedAnswer(verdict="후보 선택", explanation="어떤 타이레놀인가요?")
    res = _chat([_tool("find_drug", {"status": "candidates", "candidates": _CANDIDATES})], med)
    assert res.answer == "어떤 타이레놀인가요?"


def test_chat_symptom_answer():
    med = MedAnswer(verdict="확정", explanation="세 약을 함께 복용하지 마세요.")
    res = _chat(
        [_tool("search_by_symptom", {"status": "candidates", "candidates": _CANDIDATES}), _tool("check_dur", _JUDGEMENT)],
        med,
    )
    assert res.answer.startswith(chat_service.SYMPTOM_ANSWER)
    assert res.judgement is None


if __name__ == "__main__":
    tests = [(name, f) for name, f in globals().items() if name.startswith("test_") and callable(f)]
    failed = 0
    for name, f in tests:
        try:
            f()
            print(f"PASS {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {name} {e}")
    print(f"{len(tests) - failed} / {len(tests)} 통과")
    sys.exit(1 if failed else 0)
