"""에이전트 흐름 테스트 (03_spec 9-4, 12장)

pytest tests/test_agent.py -v
python tests/test_agent.py

LLM · DB 없이 가짜 Tool 과 가짜 에이전트로 돌림. 실제 LLM 으로 보는 평가는 eval/agent_eval.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents import agent as med_agent  # noqa: E402
from agents import flow  # noqa: E402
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
_JUDGEMENT = {"level": "caution", "title": "복용 전 약사와 상담하세요", "findings": [], "notices": []}
_NO_ONE = {"pregnant": False, "birth_year": None, "conditions": []}


class _FakeTool:
    # Tool 대신 받은 값을 기록하고 정해 둔 결과를 돌려줌
    def __init__(self, name, result):
        self.name = name
        self.result = result
        self.args = []

    def invoke(self, args):
        self.args.append(args)
        out = self.result(args) if callable(self.result) else self.result
        return out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)


def _find(args):
    # 타이레놀은 후보, 나머지는 이름 그대로 exact
    if args["name"].startswith("타이레놀"):
        return {"status": "candidates", "candidates": _CANDIDATES}
    if args["name"] == "없는약":
        return {"status": "fail", "candidates": []}
    return {"status": "exact", "item_seq": "seq-" + args["name"], "candidates": []}


def _fake_tools():
    return {
        "find_drug": _FakeTool("find_drug", _find),
        "check_dur": _FakeTool("check_dur", lambda a: {**_JUDGEMENT, "profile_applied": {k: a[k] for k in _NO_ONE}}),
        "check_daily_dose": _FakeTool("check_daily_dose", {"findings": [{"type": "daily_max", "level": "confirmed",
                                                                        "item_seqs": [], "source": "DUR", "detail": "최대량 초과"}]}),
        "search_drug_info": _FakeTool("search_drug_info", "[근거1] (0.50) 게보린정 · 사용법: 하루 3번 식후에 먹어요."),
        "get_permit_text": _FakeTool("get_permit_text", "허가 원문"),
        "search_by_symptom": _FakeTool("search_by_symptom", {"candidates": [
            {"item_seq": "s1", "item_name": "일펜정", "level": "caution", "title": "복용 전 약사와 상담하세요"},
            {"item_seq": "s2", "item_name": "디렉스정", "level": "unknown", "title": "확인 안 됨"},
        ], "notices": []}),
    }


def _with_tools(fn):
    # flow 의 Tool 을 가짜로 바꿔 fn(tools) 를 부름
    tools = _fake_tools()
    originals = {name: getattr(flow, name) for name in tools}
    for name, fake in tools.items():
        setattr(flow, name, fake)
    try:
        return fn(tools)
    finally:
        for name, original in originals.items():
            setattr(flow, name, original)


def _ctx(**kw):
    return {"question": "", "target": dict(_NO_ONE), "other": False, "confirmed": {}, "last_items": [], "pending": None, **kw}


# run_flow: 질문 종류마다 정해진 순서


def test_out_of_scope_calls_nothing():
    out = _with_tools(lambda t: flow.run_flow({"kind": "범위 밖"}, _ctx()))
    assert out["verdict"] == "범위 밖" and out["calls"] == []


def test_other_person_without_age_asks_first():
    out = _with_tools(lambda t: flow.run_flow({"kind": "판정", "drug_names": ["판콜에이"]}, _ctx(other=True)))
    assert out["verdict"] == "추가 질문" and out["asked"] == "age" and out["calls"] == []


def test_candidates_stop_before_judge():
    def run(t):
        out = flow.run_flow({"kind": "판정", "drug_names": ["판콜에이", "타이레놀"]}, _ctx())
        return out, t
    out, t = _with_tools(run)
    assert out["verdict"] == "후보 선택" and out["asked"] == "타이레놀"
    assert out["confirmed"] == {"판콜에이": "seq-판콜에이"}
    assert t["check_dur"].args == []


def test_judge_uses_target_from_code():
    target = {"pregnant": True, "birth_year": 1988, "conditions": ["고혈압"]}
    def run(t):
        return flow.run_flow({"kind": "판정", "drug_names": ["게보린"]}, _ctx(target=target)), t
    out, t = _with_tools(run)
    assert t["check_dur"].args == [{"item_seqs": ["seq-게보린"], **target}]
    assert out["verdict"] == "주의" and out["judgement"]["title"] in out["texts"]


def test_doses_add_daily_max():
    req = {"kind": "판정", "drug_names": ["게보린"], "doses": [{"name": "게보린", "per_dose": 2, "times_per_day": 4}]}
    def run(t):
        return flow.run_flow(req, _ctx()), t
    out, t = _with_tools(run)
    assert t["check_daily_dose"].args[0]["doses"] == [{"item_seq": "seq-게보린", "per_dose": 2, "times_per_day": 4}]
    assert out["verdict"] == "확정"


def test_explain_falls_back_to_permit():
    def run(t):
        t["search_drug_info"].result = flow.NOT_FOUND
        return flow.run_flow({"kind": "설명", "drug_names": ["리피토"], "query": "무슨 약이야"}, _ctx()), t
    out, t = _with_tools(run)
    assert t["get_permit_text"].args == [{"item_seq": "seq-리피토", "section": "efcy"}]
    assert out["verdict"] == "설명" and out["judgement"] is None


def test_symptom_passes_target_and_shows_candidates():
    target = {"pregnant": True, "birth_year": None, "conditions": []}
    def run(t):
        return flow.run_flow({"kind": "증상", "symptom": "발열"}, _ctx(target=target)), t
    out, t = _with_tools(run)
    assert t["search_by_symptom"].args == [{"symptom": "발열", **target}]
    assert out["symptom"] and [c["item_name"] for c in out["candidates"]] == ["일펜정", "디렉스정"]
    assert out["notices"] == ["일펜정: 복용 전 약사와 상담하세요"]


def test_no_name_uses_last_items():
    def run(t):
        return flow.run_flow({"kind": "설명", "query": "복용 간격"}, _ctx(last_items=["seq-게보린"])), t
    out, t = _with_tools(run)
    assert t["search_drug_info"].args == [{"query": "복용 간격", "item_seq": "seq-게보린"}]


def test_no_name_no_last_asks_name():
    out = _with_tools(lambda t: flow.run_flow({"kind": "판정"}, _ctx()))
    assert out["verdict"] == "후보 선택" and out["asked"] == ""


# chat: 이어지는 턴과 답 만들기


class _FakeAgent:
    # LLM 대신 consult 를 정해 둔 인자로 한 번 부르고 정해 둔 설명을 돌려줌
    def __init__(self, ctx, holder, req, explanation):
        self.ctx, self.holder, self.req, self.explanation = ctx, holder, req, explanation

    def invoke(self, inputs, config):
        if self.req is not None:
            med_agent.consult_with(self.ctx, self.holder, self.req)
        return {"structured_response": MedAnswer(explanation=self.explanation)}


def _turns(login_id, turns, profile=None):
    # turns: [(질문, LLM 이 넣을 consult 인자, LLM 설명)]
    put_profile(login_id, profile or Profile())
    original = med_agent.make_agent
    results = []
    def run(t):
        for question, req, explanation in turns:
            med_agent.make_agent = lambda ctx, holder: _FakeAgent(ctx, holder, req, explanation)
            results.append(chat_service.chat(ChatRequest(message=question), login_id))
        return t
    try:
        tools = _with_tools(run)
    finally:
        med_agent.make_agent = original
        chat_service._last_turn.pop(login_id, None)
        delete_session_profile(login_id)
    return results, tools


def test_chat_judge_keeps_llm_explanation():
    res, t = _turns("t1", [("게보린 먹어도 돼?", {"kind": "판정", "drug_names": ["게보린"]}, "게보린은 주의가 필요해요.")])
    assert res[0].judgement.level == "caution"
    assert res[0].answer == "게보린은 주의가 필요해요. " + chat_service.CLOSING


def test_chat_ungrounded_explanation_replaced():
    # 물어본 약이 아닌 다른 약 이야기를 지어내면 찾은 글을 그대로 보여 줌
    res, _ = _turns("t9", [("게보린 몇 시간 간격으로 먹어?", {"kind": "설명", "drug_names": ["게보린"], "query": "간격"},
                            "타이레놀은 4시간 간격으로 드세요.")])
    assert res[0].answer.startswith("게보린정 · 사용법: 하루 3번 식후에 먹어요.")


def test_chat_profile_from_code():
    res, t = _turns("t2", [("게보린 먹어도 돼?", {"kind": "판정", "drug_names": ["게보린"]}, "설명")],
                    Profile(pregnant=True, conditions=["고혈압"], birth_year=1988))
    assert t["check_dur"].args[0] == {"item_seqs": ["seq-게보린"], "pregnant": True, "birth_year": 1988, "conditions": ["고혈압"]}


def test_chat_age_then_button():
    # 엄마 약: 나이부터 물음 → 60세 → 후보 버튼 → 두 약을 60세 기준으로 판정 (내 정보는 안 씀)
    year = chat_service.date.today().year
    req = {"kind": "판정", "drug_names": ["판콜에이", "타이레놀"]}
    res, t = _turns("t3", [
        ("엄마가 판콜에이랑 타이레놀 같이 드셔도 돼?", req, ""),
        ("60세", {"kind": "범위 밖"}, ""),  # 이어지는 턴은 LLM 인자를 쓰지 않음
        (_CANDIDATES[1]["item_name"], {"kind": "범위 밖"}, "함께 드시지 마세요."),
    ], Profile(pregnant=True, conditions=["고혈압"]))
    assert res[0].answer == chat_service.AGE_ANSWER
    assert res[1].answer == chat_service.PICK_ANSWER and len(res[1].candidates) == 2
    assert t["check_dur"].args == [{"item_seqs": ["seq-판콜에이", "202200407"], "pregnant": False,
                                    "birth_year": year - 60, "conditions": []}]
    assert res[2].judgement is not None


def test_chat_symptom_then_old_button():
    # 증상 후보 → 버튼 하나로 판정 → 위쪽 답의 다른 버튼도 그 약으로 판정
    res, t = _turns("t4", [
        ("열나는데 무슨 약 먹어?", {"kind": "증상", "symptom": "발열"}, ""),
        ("일펜정", {"kind": "범위 밖"}, "설명"),
        ("디렉스정", {"kind": "범위 밖"}, "설명"),
    ])
    assert res[0].answer.startswith(chat_service.SYMPTOM_ANSWER)
    assert [a["item_seqs"] for a in t["check_dur"].args] == [["s1"], ["s2"]]
    assert res[2].judgement is not None


def test_chat_rename_after_fail():
    res, t = _turns("t5", [
        ("없는약 먹어도 돼?", {"kind": "판정", "drug_names": ["없는약"]}, ""),
        ("게보린", {"kind": "범위 밖"}, "설명"),
    ])
    assert res[0].answer == chat_service.NAME_AGAIN_ANSWER
    assert t["check_dur"].args[0]["item_seqs"] == ["seq-게보린"]


def test_chat_no_consult_is_error():
    res, _ = _turns("t6", [("게보린 먹어도 돼?", None, "드셔도 돼요")])
    assert res[0].answer == chat_service.ERROR_ANSWER


def test_chat_banned_word_shows_card_only():
    res, _ = _turns("t7", [("게보린 먹어도 돼?", {"kind": "판정", "drug_names": ["게보린"]}, "안전합니다.")])
    assert res[0].answer == CARD_ANSWER


def test_chat_self_word():
    # "열이 나는데"의 "나는"을 본인으로 보지 않음 → 나이부터 물음
    res, _ = _turns("t8", [("엄마가 열이 나는데 무슨 약 드시면 돼?", {"kind": "증상", "symptom": "발열"}, "")])
    assert res[0].answer == chat_service.AGE_ANSWER


def test_consult_rejects_made_up_name():
    holder = {}
    msg = med_agent.consult_with(_ctx(question="탁센 하루 최대 몇 알?"), holder, {"kind": "설명", "drug_names": ["아트센"]})
    assert "질문에 없는 약 이름" in msg and "outcome" not in holder


def test_consult_fixes_name_after_tries():
    # 두 번 다시 시켜도 틀리면 질문에서 가장 비슷한 단어를 씀
    def run(t):
        holder = {"tries": 2}
        med_agent.consult_with(_ctx(question="훼스탈 보관은 어떻게 해?"), holder, {"kind": "설명", "drug_names": ["후에스탈"], "query": "보관"})
        return holder
    holder = _with_tools(run)
    assert holder["req"]["drug_names"] == ["훼스탈"]


def test_consult_fixes_kind_to_judge():
    def run(t):
        holder = {}
        med_agent.consult_with(_ctx(question="판콜에이 먹어도 돼?"), holder, {"kind": "설명", "drug_names": ["판콜에이"]})
        return holder
    assert _with_tools(run)["outcome"]["verdict"] == "주의"


def test_banned_safe_word():
    answer, judgement = verify("설명", "이 약은 안전하게 드실 수 있어요.", None)
    assert answer == FIXED_ANSWER and judgement is None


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
