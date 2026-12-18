import json
import re

from tools.drug_tools import check_daily_dose, check_dur, find_drug, get_permit_text
from tools.search_tools import search_by_symptom, search_drug_info

LEVEL_VERDICT = {"confirmed": "확정", "caution": "주의", "unknown": "정보 없음"}
NOT_FOUND = "관련 설명을 찾지 못했어요."

# 허가 원문에서 볼 항목 (설명할 내용에 맞춰 고름)
EFCY_WORDS = re.compile(r"효능|효과|무슨 약|어디에|어떤 약")
USE_WORDS = re.compile(r"먹|복용|간격|몇|용법|용량|언제|식전|식후|최대")

# 증상 말을 효능 글에 쓰는 이름으로 (열 → 발열, 12-18 확인: "열"로 찾으면 점안액이 나옴)
SYMPTOM_NAMES = [
    (re.compile(r"열"), "발열"),
    (re.compile(r"머리"), "두통"),
    (re.compile(r"속.*쓰"), "속쓰림"),
    (re.compile(r"목.*아|인후"), "인후통"),
    (re.compile(r"치통|이가|잇몸"), "치통"),
]


def _symptom(word: str) -> str:
    return next((name for pattern, name in SYMPTOM_NAMES if pattern.search(word)), word)


def _level(findings: list[dict]) -> str:
    # 하나라도 confirmed 면 confirmed, 아니면 caution, 없으면 unknown
    levels = {f["level"] for f in findings}
    if "confirmed" in levels:
        return "confirmed"
    return "caution" if levels else "unknown"


def _section(query: str) -> str:
    if EFCY_WORDS.search(query):
        return "efcy"
    return "use_method" if USE_WORDS.search(query) else "atpn"


def run_flow(req: dict, ctx: dict) -> dict:
    """질문 종류에 따라 정해진 순서로 Tool 을 부름. LLM 은 순서를 정하지 않음

    req: kind(판정 / 설명 / 증상 / 범위 밖), drug_names, symptom, query, doses
    ctx: target(pregnant · birth_year · conditions), other(다른 사람 약), confirmed(이미 확정한 약 이름 → item_seq), last_items(직전 턴 약)
    """
    calls = []

    def call(tool, args):
        calls.append((tool.name, args))
        return tool.invoke(args)

    kind = req.get("kind")
    out = {"kind": kind, "verdict": None, "judgement": None, "candidates": [], "symptom": False,
           "texts": [], "notices": [], "confirmed": dict(ctx.get("confirmed", {})), "items": [],
           "asked": None, "calls": calls}

    if kind == "범위 밖":
        out["verdict"] = "범위 밖"
        return out

    # 다른 사람 약인데 나이를 모르면 Tool 을 부르기 전에 나이부터 물음
    if ctx["other"] and ctx["target"]["birth_year"] is None and kind in ("판정", "증상"):
        out["verdict"], out["asked"] = "추가 질문", "age"
        return out

    # 증상으로 약 찾기: 후보만 보여 주고, 고른 뒤에 판정
    if kind == "증상":
        found = json.loads(call(search_by_symptom, {"symptom": _symptom(req.get("symptom") or ""), **ctx["target"]}))
        out["verdict"], out["symptom"], out["candidates"] = "설명", True, found["candidates"]
        out["notices"] = [f"{c['item_name']}: {c['title']}" for c in found["candidates"] if c.get("level") == "caution"]
        out["notices"] += found.get("notices", [])
        return out

    # 약 이름마다 품목 확정, 하나라도 확정이 안 되면 그 약부터 물어봄
    names = req.get("drug_names") or []
    for name in names:
        if name in out["confirmed"]:
            continue
        found = json.loads(call(find_drug, {"name": name}))
        if found["status"] != "exact":
            out["verdict"], out["candidates"], out["asked"] = "후보 선택", found["candidates"], name
            return out
        out["confirmed"][name] = found["item_seq"]

    # 이름이 없으면 ("그럼 몇 시간 간격으로 먹어?") 직전 턴의 약
    items = list(dict.fromkeys(out["confirmed"][n] for n in names)) or ctx.get("last_items", [])
    if not items:
        out["verdict"], out["asked"] = "후보 선택", ""
        return out
    out["items"] = items

    if kind == "판정":
        judgement = json.loads(call(check_dur, {"item_seqs": items, **ctx["target"]}))
        # 몇 개씩 하루 몇 번 먹는지 말했을 때만 하루 합산량 계산
        doses = [{"item_seq": out["confirmed"][d["name"]], "per_dose": d["per_dose"], "times_per_day": d["times_per_day"]}
                 for d in req.get("doses") or [] if d.get("name") in out["confirmed"]]
        if doses:
            dose = json.loads(call(check_daily_dose, {"doses": doses}))
            judgement["findings"] += dose["findings"]
            judgement["notices"] += dose.get("notices", [])
            judgement["level"] = _level(judgement["findings"])
        out["judgement"], out["verdict"] = judgement, LEVEL_VERDICT[judgement["level"]]
        out["texts"] = [judgement["title"]] + [f["detail"] for f in judgement["findings"]] + judgement["notices"]

    # 설명: e약은요에서 찾고, 없으면 허가 원문 (판정만 물어도 주의사항을 찾아 설명 근거로 씀)
    query = req.get("query") or ("복용 전 주의사항" if kind == "판정" else "")
    if kind in ("판정", "설명"):
        for seq in items:
            text = call(search_drug_info, {"query": query, "item_seq": seq})
            if text == NOT_FOUND:
                text = call(get_permit_text, {"item_seq": seq, "section": _section(query)})
            out["texts"].append(text)
        if kind == "설명":
            out["verdict"] = "설명"
    return out
