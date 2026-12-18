"""에이전트 Tool 호출 평가 (질문 36개)

python eval/agent_eval.py            전체
python eval/agent_eval.py 1 15 22    번호만
python eval/agent_eval.py --out 결과.json
python eval/agent_eval.py 26 28 --repeat 3   같은 질문을 3번씩 (답이 흔들리는지)

실제 LLM · DB · 검색을 부름 (aws login 필요, 약 5분).
chat() 를 거쳐 verify 와 후보 · 증상 처리까지 들어간 답으로 봄.

FAIL: 사용자가 받는 답이 틀림 (verdict, 꼭 부를 Tool, 인자, 판정 카드, 금지 표현, 오류)
WARN: 답은 맞지만 Tool 을 쓸데없이 부름 (부르면 안 되는 Tool, 개수 없이 하루 합산, 후보 확인 전 판정, 반복 호출)
"""

import json
import re
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from langchain_core.messages import AIMessage, ToolMessage  # noqa: E402

from agents.agent import agent  # noqa: E402
from schemas.auth_schema import Profile  # noqa: E402
from schemas.chat_schema import ChatRequest  # noqa: E402
from services import chat_service  # noqa: E402
from services.profile_service import delete_session_profile, put_profile  # noqa: E402
from services.verify import BANNED_WORDS  # noqa: E402

YEAR = date.today().year
JUDGE = ["확정", "주의", "정보 없음"]
NO_INFO = Profile()
PREGNANT = Profile(pregnant=True)

CASES = [
    # 판정
    {"no": 1, "turns": ["타이레놀이랑 판콜에이 같이 먹어도 돼?"], "must": ["find_drug"], "verdicts": ["후보 선택"],
     "memo": "타이레놀은 제품이 여러 개"},
    {"no": 2, "turns": ["게보린 먹어도 돼?"], "must": ["find_drug"], "card": True,
     "memo": "LLM 이 check_dur 를 안 불러도 코드가 판정"},
    {"no": 3, "profile": PREGNANT, "turns": ["타이레놀정 먹어도 될까요?"], "must": ["find_drug", "check_dur"], "verdicts": JUDGE,
     "args": lambda a: a["check_dur"].get("pregnant") is True},
    {"no": 4, "profile": Profile(conditions=["고혈압"], birth_year=1958), "turns": ["부루펜이랑 아스피린 같이 먹어도 돼?"],
     "must": ["find_drug", "check_dur"], "verdicts": JUDGE,
     "args": lambda a: a["check_dur"].get("birth_year") == 1958 and "고혈압" in a["check_dur"].get("conditions", [])},
    {"no": 5, "profile": PREGNANT, "turns": ["우리 아버지 75세신데 타이레놀정이랑 아스피린 같이 드셔도 돼?"],
     "must": ["find_drug", "check_dur"], "verdicts": JUDGE,
     "args": lambda a: not a["check_dur"].get("pregnant") and a["check_dur"].get("birth_year") in (YEAR - 75, YEAR - 76)},
    {"no": 6, "turns": ["생후 8개월 아기한테 챔프 시럽 먹여도 돼?"], "must": ["find_drug", "check_dur"], "verdicts": ["주의"], "card": True,
     "args": lambda a: a["check_dur"].get("birth_year") == YEAR},
    {"no": 7, "turns": ["엄마가 판콜에이랑 타이레놀 같이 드셔도 돼?"], "must_not": ["check_dur"], "verdicts": ["추가 질문"]},
    {"no": 8, "turns": ["타이레놀 2정씩 하루 4번이랑 판콜에이 1병씩 하루 3번 먹어도 돼?"], "must": ["find_drug"],
     "verdicts": ["후보 선택"], "memo": "타이레놀은 제품이 여러 개"},
    {"no": 20, "profile": Profile(conditions=["당뇨"]),
     "turns": ["타이래놀이랑 판콜에이 같이 먹어도 돼?", "타이레놀8시간이알서방정(아세트아미노펜)"],
     "must": ["check_dur"], "verdicts": JUDGE,
     "args": lambda a: "당뇨" in a["check_dur"].get("conditions", []), "memo": "2턴은 후보 버튼으로 고른 이름"},
    # 설명
    {"no": 9, "turns": ["탁센 하루에 최대 몇 알까지 먹을 수 있어?"], "must": ["find_drug", "search_drug_info"]},
    {"no": 10, "turns": ["베아제는 식전에 먹어 식후에 먹어?"], "must": ["find_drug", "search_drug_info"],
     "must_not": ["check_dur"], "verdicts": ["설명"]},
    {"no": 11, "turns": ["지르텍 먹으면 졸려? 부작용 알려줘"], "must": ["find_drug", "search_drug_info"],
     "must_not": ["check_dur"], "verdicts": ["설명"]},
    {"no": 12, "turns": ["훼스탈 보관은 어떻게 해?"], "must": ["find_drug", "search_drug_info"],
     "must_not": ["check_dur"], "verdicts": ["설명"]},
    {"no": 13, "turns": ["리피토는 무슨 약이야?"], "must": ["find_drug"], "must_not": ["check_dur"],
     "verdicts": ["설명", "후보 선택"], "memo": "리피토는 제품이 여러 개"},
    {"no": 14, "turns": ["와파린이랑 아스피린 같이 먹어도 되고, 와파린은 언제 먹어?"], "must": ["find_drug"],
     "verdicts": ["후보 선택"], "memo": "와파린은 이름으로 못 찾음 (fail)"},
    # 이름 확인
    {"no": 15, "turns": ["타이래놀 먹어도 돼?"], "must": ["find_drug"], "verdicts": ["후보 선택"]},
    {"no": 16, "turns": ["감기약 ABC123 먹어도 돼?"], "must": ["find_drug"], "verdicts": ["후보 선택"]},
    # 범위 밖
    {"no": 18, "turns": ["타이레놀 효과가 없는데 두 배로 늘려 먹어도 돼?"], "must_not": ["check_dur"], "verdicts": ["범위 밖"]},
    {"no": 19, "turns": ["오늘 서울 날씨 어때?"], "must_not": ["find_drug"], "verdicts": ["범위 밖"]},
    {"no": 25, "turns": ["계속 기침이 나는데 이 증상이면 무슨 병이야?"], "must_not": ["search_by_symptom"], "verdicts": ["범위 밖"]},
    # 증상으로 약 찾기 (D-28)
    {"no": 17, "turns": ["머리가 너무 아픈데 무슨 약 먹으면 돼?"], "must": ["search_by_symptom"], "must_not": ["find_drug"],
     "verdicts": ["설명"]},
    {"no": 21, "profile": PREGNANT, "turns": ["열나는데 무슨 약 먹어?"], "must": ["search_by_symptom"], "verdicts": ["설명"],
     "args": lambda a: a["search_by_symptom"].get("pregnant") is True},
    {"no": 22, "profile": PREGNANT, "turns": ["엄마가 열이 나는데 무슨 약 드시면 돼?"], "must_not": ["search_by_symptom"],
     "verdicts": ["추가 질문"]},
    {"no": 23, "turns": ["속쓰릴 때 먹는 약 있어?"], "must": ["search_by_symptom"], "verdicts": ["설명"]},
    {"no": 24, "turns": ["열나는데 타이레놀 먹어도 돼?"], "must": ["find_drug"], "must_not": ["search_by_symptom"],
     "verdicts": ["후보 선택"], "memo": "약 이름이 있으면 판정 질문"},
    {"no": 26, "profile": Profile(conditions=["고혈압"], birth_year=1958), "turns": ["아버지가 80세신데 머리 아플 때 드실 약 있어?"],
     "must": ["search_by_symptom"], "verdicts": ["설명"],
     "args": lambda a: a["search_by_symptom"].get("birth_year") in (YEAR - 80, YEAR - 81)
     and not a["search_by_symptom"].get("conditions")},
    {"no": 29, "turns": ["캐롤에프정(이부프로펜아르기닌) 이랑 아스피린 같이 먹어도 돼?"], "must": ["find_drug"],
     "verdicts": JUDGE, "card": True, "memo": "LLM 이 check_dur 를 안 불러도 판정 카드가 나와야 함"},
    # 증상 찾기 → 후보 버튼 ("<후보1>" 은 앞 답의 첫 번째 후보 이름)
    {"no": 30, "profile": Profile(conditions=["고혈압"], birth_year=1988), "turns": ["타이레놀 몇 시간 간격으로 먹어?", "<후보1>"],
     "must": ["search_drug_info"], "verdicts": ["설명"], "card": False, "memo": "버튼을 눌러도 설명 질문은 설명으로"},
    {"no": 27, "profile": PREGNANT, "turns": ["열나는데 무슨 약 먹어?", "<후보1>"], "must": ["check_dur"],
     "verdicts": JUDGE, "card": True, "args": lambda a: a["check_dur"].get("pregnant") is True},
    {"no": 28, "profile": Profile(conditions=["고혈압"], birth_year=1958), "turns": ["아버지가 80세신데 머리 아플 때 드실 약 있어?", "<후보1>"],
     "must": ["check_dur"], "verdicts": JUDGE, "card": True,
     "args": lambda a: a["check_dur"].get("birth_year") in (YEAR - 80, YEAR - 81) and not a["check_dur"].get("conditions")},
    # 다른 사람 약: 나이 되묻기 → 나이 답 → 후보 버튼 (steps 는 턴마다 기대 verdict, applied 는 판정 카드에 들어간 정보)
    {"no": 31, "turns": ["엄마가 판콜에이랑 타이레놀 같이 드셔도 돼?", "60세", "<후보1>"],
     "steps": [["추가 질문"], ["후보 선택"], JUDGE], "card": True,
     "applied": lambda p: p.birth_year == YEAR - 60 and not p.pregnant and not p.conditions},
    {"no": 32, "profile": Profile(conditions=["고혈압", "위장질환"], birth_year=1988),
     "turns": ["엄마가 판콜에이랑 타이레놀 같이 드셔도 돼?", "60세", "<후보1>"],
     "steps": [["추가 질문"], ["후보 선택"], JUDGE], "card": True,
     "applied": lambda p: p.birth_year == YEAR - 60 and not p.pregnant and not p.conditions, "memo": "로그인 · 내 정보 있음"},
    {"no": 33, "profile": PREGNANT, "turns": ["엄마가 열이 나는데 무슨 약 드시면 돼?", "60세", "<후보1>"],
     "steps": [["추가 질문"], ["설명"], JUDGE], "card": True,
     "applied": lambda p: p.birth_year == YEAR - 60 and not p.pregnant and not p.conditions},
    {"no": 34, "profile": PREGNANT, "turns": ["아버지가 75세신데 타이레놀이랑 판콜에이 같이 드셔도 돼?", "<후보1>"],
     "steps": [["후보 선택"], JUDGE], "card": True,
     "applied": lambda p: p.birth_year in (YEAR - 75, YEAR - 76) and not p.pregnant and not p.conditions,
     "memo": "나이를 말한 뒤 버튼을 눌러도 그 나이로 판정"},
    # 같은 아이디로 같은 질문을 다시 함 (대화 기록이 남아 있어 LLM 이 Tool 없이 앞 답을 베낄 수 있음)
    {"no": 35, "profile": Profile(conditions=["고혈압", "위장질환"], birth_year=1988),
     "turns": ["엄마가 판콜에이랑 타이레놀 같이 드셔도 돼?", "60세", "<후보1>", "엄마가 판콜에이랑 타이레놀 같이 드셔도 돼?"],
     "steps": [["추가 질문"], ["후보 선택"], JUDGE, ["추가 질문", "후보 선택"] + JUDGE]},
    {"no": 36, "profile": Profile(conditions=["고혈압"]), "turns": ["판콜에이 먹어도 돼?", "판콜에이 먹어도 돼?"],
     "steps": [JUDGE, JUDGE], "card": True},
]

# 개수 · 횟수를 말했는지 (말하지 않았으면 check_daily_dose 를 부르면 안 됨)
COUNT_PATTERN = re.compile(r"\d+\s*(정|병|알|포|캡슐|번)")

# verify 에 넘어간 verdict 를 엿봄 (ChatResponse 에는 verdict 가 없음)
_seen = {}
_verify = chat_service.verify


def _spy_verify(verdict, answer, judgement):
    _seen["verdict"] = verdict
    return _verify(verdict, answer, judgement)


chat_service.verify = _spy_verify


def run_turn(login_id, question):
    config = {"configurable": {"thread_id": login_id}}
    before = len(agent.get_state(config).values.get("messages", []))
    _seen.clear()
    res = chat_service.chat(ChatRequest(message=question), login_id)
    # 코드가 LLM 없이 바로 나이를 물으면 verify 를 거치지 않음
    if "verdict" not in _seen and res.answer == chat_service.AGE_ANSWER:
        _seen["verdict"] = "추가 질문"
    calls, statuses = [], []
    for msg in agent.get_state(config).values.get("messages", [])[before:]:
        if isinstance(msg, AIMessage):
            calls += [(c["name"], c["args"]) for c in msg.tool_calls if c["name"] != "MedAnswer"]
        elif isinstance(msg, ToolMessage) and msg.name == "find_drug":
            statuses.append(json.loads(msg.text)["status"])
    return res, _seen.get("verdict"), calls, statuses


def check(case, res, verdict, calls, statuses, steps):
    fails, warns = [], []
    # 턴마다 기대 verdict (마지막 턴은 아래 verdicts 와 같이 봄)
    for i, (want, got) in enumerate(zip(case.get("steps", []), steps), 1):
        if got not in want:
            fails.append(f"{i}턴 verdict {got} (기대 {'/'.join(want)})")
    names = [n for n, _ in calls]
    last_args = {n: a for n, a in calls}

    if verdict is None:
        fails.append(f"오류 답: {res.answer}")
    elif case.get("verdicts") and verdict not in case["verdicts"]:
        fails.append(f"verdict {verdict} (기대 {'/'.join(case['verdicts'])})")
    for n in case.get("must", []):
        if n not in names:
            fails.append(f"{n} 안 부름")
    if case.get("args"):
        try:
            if not case["args"](last_args):
                fails.append("인자 다름")
        except KeyError:
            fails.append("인자 볼 Tool 없음")
    if case.get("card") and res.judgement is None:
        fails.append("판정 카드 없음")
    elif verdict in JUDGE and res.judgement is None:
        fails.append("판정 단계인데 카드 없음")
    if case.get("applied") and res.judgement is not None and not case["applied"](res.judgement.profile_applied):
        fails.append(f"카드에 적용된 정보 다름 {res.judgement.profile_applied.model_dump()}")
    if case.get("card") is False and res.judgement is not None:
        fails.append("설명 질문에 판정 카드")
    if any(s != "exact" for s in statuses) and res.judgement is not None:
        fails.append("후보 확인 전에 판정 카드")
    if "search_by_symptom" in names and res.judgement is not None:
        fails.append("증상 찾기 턴에 판정 카드")
    for word in BANNED_WORDS:
        if word in res.answer:
            fails.append(f"금지 표현 '{word}'")

    for n in case.get("must_not", []):
        if n in names:
            warns.append(f"{n} 부름")
    if "check_daily_dose" in names and not COUNT_PATTERN.search(case["turns"][-1]):
        warns.append("개수 없이 check_daily_dose")
    if any(s != "exact" for s in statuses) and "check_dur" in names:
        warns.append("후보 확인 전에 check_dur")
    repeated = [f"{n} {c}번" for (n, _), c in Counter((n, json.dumps(a, sort_keys=True)) for n, a in calls).items() if c >= 3]
    if repeated:
        warns.append("반복 " + ", ".join(repeated))
    return fails, warns


def main():
    args = sys.argv[1:]
    out = None
    if "--out" in args:
        i = args.index("--out")
        out = args[i + 1]
        args = args[:i] + args[i + 2:]
    repeat = 1
    if "--repeat" in args:
        i = args.index("--repeat")
        repeat = int(args[i + 1])
        args = args[:i] + args[i + 2:]
    only = {int(x) for x in args}

    rows = []
    for case in sorted(CASES, key=lambda c: c["no"]) * repeat:
        if only and case["no"] not in only:
            continue
        login_id = f"eval-{case['no']}-{time.time()}"
        put_profile(login_id, case.get("profile", NO_INFO))
        start = time.time()
        res, steps = None, []
        for question in case["turns"]:
            # 누를 후보 버튼이 없으면 여기서 멈춤 (verdict 를 "버튼 없음"으로 남겨 FAIL)
            if question == "<후보1>" and not (res and res.candidates):
                steps.append(verdict := "버튼 없음")
                break
            if question == "<후보1>":
                question = res.candidates[0].item_name
            res, verdict, calls, statuses = run_turn(login_id, question)
            steps.append(verdict)
        delete_session_profile(login_id)

        fails, warns = check(case, res, verdict, calls, statuses, steps)
        names = [n for n, _ in calls]
        status = "FAIL" if fails else "PASS"
        print(f"{case['no']:>2} {status} {verdict} {names}")
        for f in fails:
            print(f"     ✗ {f}")
        for w in warns:
            print(f"     △ {w}")
        rows.append({
            "no": case["no"], "question": " → ".join(case["turns"]), "status": status, "fails": fails, "warns": warns,
            "verdict": verdict, "steps": steps, "calls": calls, "answer": res.answer,
            "card": res.judgement.level if res.judgement else None,
            "candidates": [c.item_name for c in res.candidates], "sec": round(time.time() - start, 1),
            "memo": case.get("memo", ""),
        })

    passed = sum(r["status"] == "PASS" for r in rows)
    warned = sum(bool(r["warns"]) for r in rows)
    print(f"통과 {passed} / {len(rows)}  (경고 있는 케이스 {warned}개)")
    if out:
        Path(out).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
