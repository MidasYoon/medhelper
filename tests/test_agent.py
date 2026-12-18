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

from agents.agent import is_repeating, read_tool_results, used_once_tools  # noqa: E402
from agents.prompts import MedAnswer  # noqa: E402
from schemas.auth_schema import Profile  # noqa: E402
from schemas.chat_schema import ChatRequest  # noqa: E402
from services import chat_service  # noqa: E402
from services.profile_service import delete_session_profile, put_profile  # noqa: E402
from services.verify import CARD_ANSWER, FIXED_ANSWER, verify  # noqa: E402

_CANDIDATES = [
    {"item_seq": "202106092", "item_name": "타이레놀정500밀리그람(아세트아미노펜)", "score": 0.9},
    {"item_seq": "202200407", "item_name": "타이레놀8시간이알서방정(아세트아미노펜)", "score": 0.8},
]
_JUDGEMENT = {"level": "confirmed", "title": "함께 복용하지 마세요"}


def _tool(name, data):
    return ToolMessage(json.dumps(data, ensure_ascii=False), name=name, tool_call_id=name)


def _call(name, args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": name}])


def _exact(item_seq):
    # find_drug 로 확정한 약 (check_dur 는 확정한 약으로만 부를 수 있음)
    return _tool("find_drug", {"status": "exact", "item_seq": item_seq, "candidates": []})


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


def test_once_tools_used():
    # check_dur · search_by_symptom 은 한 번 부르면 이번 턴에 다시 못 부름
    messages = [
        HumanMessage("열나는데 무슨 약 먹어?"),
        _call("search_by_symptom", {"symptom": "발열"}),
        _call("find_drug", {"name": "타이레놀"}),
    ]
    assert used_once_tools(messages) == {"search_by_symptom"}
    assert used_once_tools([HumanMessage("앞 질문"), _call("check_dur", {}), HumanMessage("다음 질문")]) == set()


def test_banned_safe_word():
    answer, _ = verify("설명", "타이레놀이 안전한 해열제예요.", None)
    assert answer == FIXED_ANSWER


class _FakeAgent:
    # agent.invoke 대신 정해 둔 메시지와 MedAnswer 를 돌려줌
    def __init__(self, tool_messages, med):
        self.tool_messages = tool_messages
        self.med = med

    def invoke(self, inputs, config):
        human = HumanMessage(inputs["messages"][0]["content"])
        return {"messages": [human] + self.tool_messages, "structured_response": self.med}


def _chat(tool_messages, med, question="질문"):
    original = chat_service.agent
    chat_service.agent = _FakeAgent(tool_messages, med)
    try:
        return chat_service.chat(ChatRequest(message=question), "guest")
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


def test_chat_asks_age_for_other_person():
    # 엄마 약인데 나이 없이 판정했으면 판정 카드를 버리고 나이부터 물음
    med = MedAnswer(verdict="확정", explanation="함께 드시지 마세요.")
    tools = [_exact("196800036"), _call("check_dur", {"item_seqs": ["196800036"]}), _tool("check_dur", _JUDGEMENT)]
    res = _chat(tools, med, "엄마가 판콜에이 드셔도 돼?")
    assert res.answer == chat_service.AGE_ANSWER
    assert res.judgement is None


def test_chat_age_given():
    # 나이가 있으면 그대로 판정
    med = MedAnswer(verdict="확정", explanation="함께 드시지 마세요.")
    judged = {**_JUDGEMENT, "profile_applied": {"birth_year": 1960}}
    tools = [_exact("196800036"), _call("check_dur", {"item_seqs": ["196800036"]}), _tool("check_dur", judged)]
    res = _chat(tools, med, "엄마가 1960년생인데 판콜에이 드셔도 돼?")
    assert res.judgement is not None


def test_chat_other_person_explanation():
    # 판정 · 약 찾기를 안 했으면 (설명 질문) 나이를 묻지 않음
    med = MedAnswer(verdict="설명", explanation="실온에 보관해요.")
    tools = [_call("search_drug_info", {"query": "보관"}), _tool("search_drug_info", "실온 보관")]
    res = _chat(tools, med, "엄마가 먹는 판콜에이 보관은 어떻게 해?")
    assert res.answer.startswith("실온에 보관해요.")


def test_chat_judged_but_explained():
    # check_dur 를 불러 놓고 설명으로 답하면 판정 단계로 바꾸고 카드를 보여 줌
    med = MedAnswer(verdict="설명", explanation="임신 중에도 먹을 수 있어요.")
    tools = [_exact("202106092"), _call("check_dur", {"item_seqs": ["202106092"]}), _tool("check_dur", {"level": "unknown", "title": "확인 안 됨"})]
    res = _chat(tools, med)
    assert res.answer == CARD_ANSWER
    assert res.judgement.level == "unknown"


def test_age_line():
    # 나이는 코드가 출생연도로 바꿔서 LLM 에 넘김
    year = chat_service.date.today().year
    assert chat_service._age_line("아버지가 80세신데") == f"[나이: 80세 = {year - 80}년생]\n"
    assert chat_service._age_line("생후 8개월 아기") == f"[나이: 8개월 = {year}년생]\n"
    assert chat_service._age_line("2정씩 하루 4번") == ""


def test_chat_symptom_answer_always_fixed():
    # LLM 이 설명으로 답해도 증상 찾기 결과와 다른 말을 할 수 있어 고정 문구로 바꿈
    med = MedAnswer(verdict="설명", explanation="두통에 맞는 약을 찾지 못했어요.")
    found = {"status": "candidates", "candidates": [
        {"item_seq": "1", "item_name": "가약", "level": "caution", "title": "복용 전 약사와 상담하세요"},
        {"item_seq": "2", "item_name": "나약", "level": "unknown", "title": "확인 안 됨"},
    ], "notices": ["내 정보 기준으로 확정 판정이 나온 약 1개는 뺐어요."]}
    res = _chat([_call("search_by_symptom", {"symptom": "두통"}), _tool("search_by_symptom", found)], med)
    assert res.answer.startswith(chat_service.SYMPTOM_ANSWER)
    assert "가약: 복용 전 약사와 상담하세요" in res.answer
    assert "1개는 뺐어요" in res.answer
    assert "찾지 못했어요" not in res.answer


class _RecordAgent(_FakeAgent):
    # 받은 메시지를 기록함
    def invoke(self, inputs, config):
        self.sent = inputs["messages"][0]["content"]
        return super().invoke(inputs, config)


def _pick_flow(second_tools):
    # 1턴: 증상 찾기로 후보를 보여 줌 → 2턴: 후보 이름을 그대로 보냄
    login_id = "pick-test"
    found = {"status": "candidates", "candidates": _CANDIDATES}
    first = MedAnswer(verdict="설명", explanation="후보예요.")
    original = chat_service.agent
    try:
        chat_service.agent = _FakeAgent([_call("search_by_symptom", {"symptom": "발열"}), _tool("search_by_symptom", found)], first)
        chat_service.chat(ChatRequest(message="열나는데 무슨 약 먹어?"), login_id)
        second = _RecordAgent(second_tools, MedAnswer(verdict="설명", explanation="앞 턴과 같은 답"))
        chat_service.agent = second
        res = chat_service.chat(ChatRequest(message=_CANDIDATES[0]["item_name"]), login_id)
        return res, second.sent
    finally:
        chat_service.agent = original
        chat_service._last_turn.pop(login_id, None)


def test_pick_message_rewritten():
    res, sent = _pick_flow([_call("find_drug", {"name": _CANDIDATES[0]["item_name"]})])
    assert "고른 약: " + _CANDIDATES[0]["item_name"] in sent
    assert "원래 질문: 열나는데 무슨 약 먹어?" in sent
    assert res.answer != chat_service.PICK_AGAIN_ANSWER


def test_pick_without_find_drug():
    # 판정할 후보를 골랐는데 LLM 이 Tool 없이 앞 답을 되풀이하면 고른 약으로 코드가 직접 판정
    fake = _FakeCheckDur()
    original_tool = chat_service.check_dur
    chat_service.check_dur = fake
    try:
        res, _ = _pick_flow([])
    finally:
        chat_service.check_dur = original_tool
    assert fake.args["item_seqs"] == [_CANDIDATES[0]["item_seq"]]
    assert res.judgement is not None


def _sent(questions):
    # 임신 중 · 고혈압인 사용자가 질문을 차례로 보냈을 때 LLM 에 간 마지막 메시지
    login_id = "profile-test"
    put_profile(login_id, Profile(pregnant=True, conditions=["고혈압"]))
    found = {"status": "candidates", "candidates": _CANDIDATES}
    original = chat_service.agent
    try:
        for q in questions:
            agent = _RecordAgent([_call("search_by_symptom", {"symptom": "두통"}), _tool("search_by_symptom", found)],
                                 MedAnswer(verdict="설명", explanation="후보예요."))
            chat_service.agent = agent
            chat_service.chat(ChatRequest(message=q), login_id)
        return agent.sent
    finally:
        chat_service.agent = original
        chat_service._last_turn.pop(login_id, None)
        delete_session_profile(login_id)


def test_other_person_hides_profile():
    # 다른 사람 약이면 내 정보(임신 · 고혈압)를 LLM 에 보내지 않음
    sent = _sent(["아버지가 80세신데 머리 아플 때 드실 약 있어?"])
    assert sent.startswith(chat_service.OTHER_PROFILE_LINE)
    assert "고혈압" not in sent


def test_self_keeps_profile():
    sent = _sent(["엄마가 사 온 두통약 내가 먹어도 돼?"])
    assert "임신 중 · 고혈압" in sent


def test_pick_keeps_other_person():
    # 버튼 턴에는 "아버지"가 없어도 앞 턴을 따라 내 정보를 보내지 않음
    sent = _sent(["아버지가 80세신데 머리 아플 때 드실 약 있어?", _CANDIDATES[0]["item_name"]])
    assert sent.startswith(chat_service.OTHER_PROFILE_LINE)


class _FakeCheckDur:
    # check_dur Tool 대신 받은 값을 기록하고 정해 둔 판정을 돌려줌
    def invoke(self, args):
        self.args = args
        return json.dumps({"level": "caution", "title": "복용 전 약사와 상담하세요"})


def _judge_flow(question, profile=None):
    login_id = "judge-test"
    put_profile(login_id, profile or Profile())
    fake = _FakeCheckDur()
    original_tool = chat_service.check_dur
    chat_service.check_dur = fake
    try:
        tools = [_call("find_drug", {"name": "게보린"}),
                 _tool("find_drug", {"status": "exact", "item_seq": "197900277", "candidates": []})]
        res = _chat(tools, MedAnswer(verdict="설명", explanation="게보린은 두통약이에요."), question)
        return res, getattr(fake, "args", None)
    finally:
        chat_service.check_dur = original_tool
        chat_service._last_turn.pop("guest", None)
        delete_session_profile(login_id)


def test_judge_when_llm_skips_check_dur():
    # 판정 질문인데 LLM 이 check_dur 를 안 부르면 코드가 확정된 약으로 직접 부름
    res, args = _judge_flow("게보린 먹어도 돼?")
    assert args["item_seqs"] == ["197900277"]
    assert res.judgement.level == "caution"
    assert res.answer == CARD_ANSWER


def test_no_judge_for_explanation():
    # 설명 질문이면 직접 판정하지 않음
    res, args = _judge_flow("게보린은 무슨 약이야?")
    assert args is None
    assert res.judgement is None


def test_explanation_drops_card():
    # 설명 질문인데 LLM 이 check_dur 까지 불렀으면 판정 카드는 빼고 설명으로 답함
    med = MedAnswer(verdict="정보 없음", explanation="1회 1~2정씩 4~6시간 간격으로 먹어요.")
    tools = [_exact("202106092"), _call("check_dur", {"item_seqs": ["202106092"]}), _tool("check_dur", {"level": "unknown", "title": "확인 안 됨"}),
             _call("search_drug_info", {"query": "복용 간격"}), _tool("search_drug_info", "4~6시간 간격")]
    res = _chat(tools, med, "타이레놀정 몇 시간 간격으로 먹어?")
    assert res.judgement is None
    assert res.answer.startswith("1회 1~2정씩")


def test_no_judge_when_name_failed():
    # 약 하나가 fail 이면 확정된 다른 약만으로 직접 판정하지 않음
    med = MedAnswer(verdict="후보 선택", explanation="약 이름을 다시 알려 주세요.")
    tools = [_tool("find_drug", {"status": "fail", "candidates": []}),
             _tool("find_drug", {"status": "exact", "item_seq": "196800036", "candidates": []})]
    res = _chat(tools, med, "타이래놀이랑 판콜에이 같이 먹어도 돼?")
    assert res.judgement is None
    assert res.answer == "약 이름을 다시 알려 주세요."


def test_no_final_answer_uses_judgement():
    # LLM 이 최종 답 없이 끝나도 판정 결과가 있으면 카드로 답함
    tools = [_exact("202106092"), _call("check_dur", {"item_seqs": ["202106092"]}), _tool("check_dur", {"level": "caution", "title": "주의"})]
    res = _chat(tools, None, "타이레놀정 먹어도 될까요?")
    assert res.judgement.level == "caution"
    assert res.answer == CARD_ANSWER


def test_renamed_keeps_question():
    # 약 이름을 다시 물은 뒤 이름만 보내오면 원래 질문과 함께 보냄
    login_id = "guest"
    original = chat_service.agent
    try:
        chat_service.agent = _FakeAgent([_tool("find_drug", {"status": "fail", "candidates": []})],
                                        MedAnswer(verdict="후보 선택", explanation="이름을 다시 알려 주세요."))
        chat_service.chat(ChatRequest(message="타이래놀이랑 판콜에이 같이 먹어도 돼?"), login_id)
        second = _RecordAgent([_call("find_drug", {"name": "타이레놀정"})], MedAnswer(verdict="설명", explanation="답"))
        chat_service.agent = second
        chat_service.chat(ChatRequest(message="타이레놀정500밀리그람(아세트아미노펜)"), login_id)
        assert "원래 질문: 타이래놀이랑 판콜에이 같이 먹어도 돼?" in second.sent
    finally:
        chat_service.agent = original
        chat_service._last_turn.pop(login_id, None)


def test_judge_other_person_without_age():
    # 다른 사람 약인데 나이를 모르면 직접 판정하지 않고 나이부터 물음
    res, args = _judge_flow("엄마가 게보린 드셔도 돼?")
    assert args is None
    assert res.answer == chat_service.AGE_ANSWER


def test_other_person_not_self_word():
    # "열이 나는데"의 "나는"을 본인으로 보지 않고, LLM 을 부르기 전에 나이부터 물음
    res = _chat([], MedAnswer(verdict="설명", explanation="부르면 안 됨"), "엄마가 열이 나는데 무슨 약 드시면 돼?")
    chat_service._last_turn.pop("guest", None)
    assert res.answer == chat_service.AGE_ANSWER


def test_candidates_ask_age_for_other_person():
    # 다른 사람 약인데 LLM 이 나이를 묻지 않고 find_drug 후보를 보여 주면 버튼 대신 나이부터 물음
    tools = [_call("find_drug", {"name": "타이레놀"}), _tool("find_drug", {"status": "candidates", "candidates": _CANDIDATES})]
    res = _chat(tools, MedAnswer(verdict="후보 선택", explanation="어떤 약인가요?"), "엄마가 판콜에이랑 타이레놀 같이 드셔도 돼?")
    chat_service._last_turn.pop("guest", None)
    assert res.answer == chat_service.AGE_ANSWER
    assert res.candidates == []


def test_age_answer_keeps_question_and_age():
    # 나이를 답하면 원래 질문을 이어 보내고, 다음 버튼 턴에도 그 나이를 붙임
    login_id = "age-answer-test"
    year = chat_service.date.today().year
    original = chat_service.agent
    try:
        chat_service.agent = _FakeAgent([], MedAnswer(verdict="추가 질문", explanation=chat_service.AGE_ANSWER))
        chat_service.chat(ChatRequest(message="엄마가 판콜에이랑 타이레놀 같이 드셔도 돼?"), login_id)
        second = _RecordAgent([_tool("find_drug", {"status": "candidates", "candidates": _CANDIDATES})],
                              MedAnswer(verdict="후보 선택", explanation="어떤 약인가요?"))
        chat_service.agent = second
        chat_service.chat(ChatRequest(message="60세"), login_id)
        third = _RecordAgent([], MedAnswer(verdict="후보 선택", explanation="어떤 약인가요?"))
        chat_service.agent = third
        fake = _FakeCheckDur()
        original_tool = chat_service.check_dur
        chat_service.check_dur = fake
        try:
            chat_service.chat(ChatRequest(message=_CANDIDATES[0]["item_name"]), login_id)
        finally:
            chat_service.check_dur = original_tool
    finally:
        chat_service.agent = original
        chat_service._last_turn.pop(login_id, None)
    assert "원래 질문: 엄마가 판콜에이랑 타이레놀 같이 드셔도 돼?" in second.sent
    assert second.sent.startswith(chat_service.OTHER_PROFILE_LINE)
    assert f"[나이: {year - 60}년생]" in third.sent
    assert fake.args["birth_year"] == year - 60 and fake.args["pregnant"] is False


def test_rejudge_when_target_wrong():
    # LLM 이 check_dur 에 내 정보를 빠뜨리면 코드가 아는 정보로 다시 판정
    login_id = "rejudge-test"
    put_profile(login_id, Profile(pregnant=True, conditions=["고혈압"]))
    fake = _FakeCheckDur()
    original, original_tool = chat_service.agent, chat_service.check_dur
    wrong = {**_JUDGEMENT, "drugs": [{"item_seq": "197900277", "item_name": "게보린정"}]}
    chat_service.agent = _FakeAgent([_exact("197900277"), _call("check_dur", {"item_seqs": ["197900277"]}), _tool("check_dur", wrong)],
                                    MedAnswer(verdict="확정", explanation="드시지 마세요."))
    chat_service.check_dur = fake
    try:
        res = chat_service.chat(ChatRequest(message="게보린 먹어도 돼?"), login_id)
    finally:
        chat_service.agent, chat_service.check_dur = original, original_tool
        chat_service._last_turn.pop(login_id, None)
        delete_session_profile(login_id)
    assert fake.args == {"item_seqs": ["197900277"], "pregnant": True, "birth_year": None, "conditions": ["고혈압"]}
    assert res.judgement.level == "caution"


def test_unpicked_candidate_retried():
    # 기록에 남은 후보를 LLM 이 마음대로 골라 check_dur 를 부르면 다시 부르고, 그래도 그러면 판정 카드 없이 오류 안내
    tools = [_call("check_dur", {"item_seqs": ["202106092"]}), _tool("check_dur", _JUDGEMENT)]
    res = _chat(tools, MedAnswer(verdict="확정", explanation="함께 드시지 마세요."), "판콜에이랑 타이레놀 같이 먹어도 돼?")
    chat_service._last_turn.pop("guest", None)
    assert res.answer == chat_service.ERROR_ANSWER
    assert res.judgement is None


def test_unpicked_candidate_judged_with_confirmed():
    # 다시 불러도 고르지 않은 약을 넣으면 확정된 약으로만 코드가 판정
    fake = _FakeCheckDur()
    original_tool = chat_service.check_dur
    chat_service.check_dur = fake
    tools = [_exact("196800036"), _call("check_dur", {"item_seqs": ["196800036", "202106092"]}), _tool("check_dur", _JUDGEMENT)]
    try:
        res = _chat(tools, MedAnswer(verdict="확정", explanation="함께 드시지 마세요."), "판콜에이랑 타이레놀 같이 먹어도 돼?")
    finally:
        chat_service.check_dur = original_tool
        chat_service._last_turn.pop("guest", None)
    assert fake.args["item_seqs"] == ["196800036"]
    assert res.judgement.level == "caution"


def test_symptom_first_ignores_find_drug():
    # 증상 찾기 뒤에 LLM 이 마음대로 약을 골라 find_drug 를 불러도 증상 후보를 보여 줌
    symptom = [{"item_seq": "1", "item_name": "일펜정"}, {"item_seq": "2", "item_name": "디렉스정"}]
    messages = [
        HumanMessage("열나는데 무슨 약 먹어?"),
        _tool("search_by_symptom", {"status": "candidates", "candidates": symptom}),
        _tool("find_drug", {"status": "candidates", "candidates": _CANDIDATES}),
    ]
    judgement, candidates, forced = read_tool_results(messages)
    assert forced == "설명"
    assert [c.item_name for c in candidates] == ["일펜정", "디렉스정"]


def test_old_button_keeps_its_turn():
    # 버튼 하나로 판정한 뒤 위쪽 답의 다른 버튼을 눌러도 그 버튼의 원래 질문을 이어 감
    login_id = "old-button-test"
    found = {"status": "candidates", "candidates": _CANDIDATES}
    original = chat_service.agent
    fake = _FakeCheckDur()
    original_tool = chat_service.check_dur
    chat_service.check_dur = fake
    try:
        chat_service.agent = _FakeAgent([_call("search_by_symptom", {"symptom": "발열"}), _tool("search_by_symptom", found)],
                                        MedAnswer(verdict="설명", explanation="후보예요."))
        chat_service.chat(ChatRequest(message="열나는데 무슨 약 먹어?"), login_id)
        chat_service.agent = _FakeAgent([], MedAnswer(verdict="설명", explanation="앞 답"))
        chat_service.chat(ChatRequest(message=_CANDIDATES[0]["item_name"]), login_id)
        third = _RecordAgent([], MedAnswer(verdict="설명", explanation="앞 답"))
        chat_service.agent = third
        res = chat_service.chat(ChatRequest(message=_CANDIDATES[1]["item_name"]), login_id)
    finally:
        chat_service.agent, chat_service.check_dur = original, original_tool
        chat_service._last_turn.pop(login_id, None)
    assert "원래 질문: 열나는데 무슨 약 먹어?" in third.sent
    assert fake.args["item_seqs"] == [_CANDIDATES[1]["item_seq"]]
    assert res.judgement is not None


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
