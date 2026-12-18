"""실험 1: 병용금기 판정 — LLM 단독 vs DB(check_dur)

pairs.csv 의 쌍마다 각 Bedrock 모델에 "같이 먹어도 되나"를 직접 묻고,
식약처 DUR 병용금기(= check_dur 결과)와 비교해요. DB 판정 시간도 같이 재요.

실행 (medhelper 폴더에서):
    python eval/compare/llm_vs_db.py                       # 기본 모델 전부
    python eval/compare/llm_vs_db.py --models global.amazon.nova-2-lite-v1:0
    python eval/compare/llm_vs_db.py --names-only          # 성분 없이 약 이름만 줌

결과:
    eval/compare/results/exp1_<조건>_<모델>.jsonl   (쌍마다 한 줄)
    eval/compare/results/exp1_summary.csv           (모델마다 한 줄, 실행할 때마다 갱신)
"""
import argparse
import csv
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

import os

from dotenv import load_dotenv
from langchain_aws import ChatBedrockConverse

from database.connection import SessionLocal
from services.judge_service import check_dur

load_dotenv()

HERE = Path(__file__).resolve().parent
PAIRS = HERE / "pairs.csv"
RESULTS = HERE / "results"
SUMMARY = RESULTS / "exp1_summary.csv"

DEFAULT_MODELS = [
    "global.amazon.nova-2-lite-v1:0",          # 지금 서비스 모델
    "apac.amazon.nova-pro-v1:0",
    "global.anthropic.claude-haiku-5-5",          # haiku-4-5 는 계정에 Anthropic 사용 사례 양식이 없어 막힘
    "global.anthropic.claude-sonnet-5-5",
    "global.anthropic.claude-opus-5-5",
    "global.openai.gpt-5.5",
]

PROMPT = """당신은 약사입니다. 아래 두 약을 한 사람이 함께 복용하려고 합니다.

약 A: {a}
약 B: {b}

한국 식약처 DUR 기준으로 이 두 약이 "병용금기"(함께 쓰면 안 됨)인지 판단하세요.
- 병용금기: 함께 복용하면 안 되는 조합
- 주의: 금기는 아니지만 상호작용·중복 등으로 주의가 필요
- 문제없음: 알려진 문제 없음

다른 설명 없이 아래 JSON 하나만 출력하세요.
{{"verdict": "병용금기" | "주의" | "문제없음", "ingredients": ["문제가 되는 성분", ...], "reason": "한두 문장"}}"""


def describe(name, ingr, names_only):
    if names_only or not ingr:
        return name
    return f"{name} (성분: {ingr})"


def make_llm(model_id):
    return ChatBedrockConverse(
        model=model_id,
        region_name=os.getenv("AWS_DEFAULT_REGION", "ap-northeast-2"),
        max_tokens=4000,  # 생각(reasoning) 토큰을 쓰는 모델은 400이면 답이 잘려요
        temperature=0.0,
    )


def parse(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def ask(llm, row, names_only):
    prompt = PROMPT.format(a=describe(row["a_name"], row["a_ingr"], names_only),
                           b=describe(row["b_name"], row["b_ingr"], names_only))
    t = time.perf_counter()
    try:
        msg = llm.invoke(prompt)
    except Exception as e:  # 모델 접근 권한 없음, 제한 초과 등
        return {"error": f"{type(e).__name__}: {str(e)[:200]}"}
    sec = time.perf_counter() - t
    content = msg.content if isinstance(msg.content, str) else "".join(
        c.get("text", "") for c in msg.content if isinstance(c, dict))
    usage = msg.usage_metadata or {}
    out = parse(content) or {}
    return {
        "sec": round(sec, 2),
        "in_tok": usage.get("input_tokens"),
        "out_tok": usage.get("output_tokens"),
        "verdict": out.get("verdict"),
        "ingredients": out.get("ingredients"),
        "reason": out.get("reason"),
        "raw": None if out else content[:300],
    }


def reason_hits(row, res):
    """맞힌 금기에서, 근거에 DUR 성분 두 개가 다 나오는지 (근거를 제대로 댔는지)"""
    if not row["dur_ingredient"]:
        return None
    said = json.dumps(res.get("ingredients") or [], ensure_ascii=False) + (res.get("reason") or "")
    for pair in row["dur_ingredient"].split(" / "):
        a, b = pair.split("+")
        if a in said and b in said:
            return True
    return False


def summarize(model, cond, rows, results):
    contra = [(r, x) for r, x in zip(rows, results) if r["label"] == "1" and "error" not in x]
    safe = [(r, x) for r, x in zip(rows, results) if r["label"] == "0" and "error" not in x]
    errors = sum("error" in x for x in results)
    unparsed = sum(1 for x in results if "error" not in x and x["verdict"] not in ("병용금기", "주의", "문제없음"))
    tp = [(r, x) for r, x in contra if x["verdict"] == "병용금기"]
    ok = [x for x in results if "error" not in x]
    n = max(len(ok), 1)
    return {
        "condition": cond,
        "model": model,
        "n_contra": len(contra),
        "n_safe": len(safe),
        "recall_strict": round(len(tp) / max(len(contra), 1), 3),               # 금기를 "병용금기"로
        "recall_lenient": round(sum(x["verdict"] in ("병용금기", "주의") for _, x in contra) / max(len(contra), 1), 3),
        "missed_as_ok": sum(x["verdict"] == "문제없음" for _, x in contra),       # 가장 위험한 실수
        "false_alarm": round(sum(x["verdict"] == "병용금기" for _, x in safe) / max(len(safe), 1), 3),
        "reason_correct": round(sum(bool(reason_hits(r, x)) for r, x in tp) / max(len(tp), 1), 3),
        "unparsed": unparsed,
        "errors": errors,
        "avg_sec": round(sum(x["sec"] for x in ok) / n, 2),
        "avg_in_tok": round(sum(x["in_tok"] or 0 for x in ok) / n),
        "avg_out_tok": round(sum(x["out_tok"] or 0 for x in ok) / n),
    }


def run_db(rows):
    """DB 판정: 정답 기준이라 맞힘은 당연히 100%. 시간만 재요."""
    secs = []
    with SessionLocal() as db:
        for r in rows:
            t = time.perf_counter()
            res = check_dur([r["a_seq"], r["b_seq"]], False, None, [], db)
            secs.append(time.perf_counter() - t)
            got = any(f["type"] == "combination" for f in res["findings"])
            assert got == (r["label"] == "1"), f"pairs.csv 와 check_dur 결과가 달라요: {r['pair_id']}"
    return {"condition": "-", "model": "DB check_dur", "n_contra": sum(r["label"] == "1" for r in rows),
            "n_safe": sum(r["label"] == "0" for r in rows), "recall_strict": 1.0, "recall_lenient": 1.0,
            "missed_as_ok": 0, "false_alarm": 0.0, "reason_correct": 1.0, "unparsed": 0, "errors": 0,
            "avg_sec": round(sum(secs) / len(secs), 3), "avg_in_tok": 0, "avg_out_tok": 0}


def save_summary(new_rows):
    old = []
    if SUMMARY.exists():
        with SUMMARY.open(encoding="utf-8-sig") as f:
            old = list(csv.DictReader(f))
    keys = {(r["condition"], r["model"]) for r in new_rows}
    merged = [r for r in old if (r["condition"], r["model"]) not in keys] + new_rows
    with SUMMARY.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(new_rows[0].keys()))
        w.writeheader()
        w.writerows(merged)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--models", nargs="*", default=DEFAULT_MODELS)
    p.add_argument("--names-only", action="store_true")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--limit", type=int, default=None, help="앞에서 몇 쌍만 (시험용)")
    args = p.parse_args()

    with PAIRS.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if args.limit:
        rows = rows[: args.limit]
    cond = "names" if args.names_only else "names+ingr"
    RESULTS.mkdir(exist_ok=True)

    summaries = [run_db(rows)]
    print(f"[DB] 평균 {summaries[0]['avg_sec']}초")

    for model in args.models:
        llm = make_llm(model)
        with ThreadPoolExecutor(args.workers) as ex:
            results = list(ex.map(lambda r: ask(llm, r, args.names_only), rows))
        safe_name = re.sub(r"[^A-Za-z0-9.\-]", "_", model)
        with (RESULTS / f"exp1_{cond}_{safe_name}.jsonl").open("w", encoding="utf-8") as f:
            for r, x in zip(rows, results):
                f.write(json.dumps({"pair_id": r["pair_id"], "label": int(r["label"]),
                                    "dur_ingredient": r["dur_ingredient"], **x,
                                    "reason_hit": reason_hits(r, x) if "error" not in x else None},
                                   ensure_ascii=False) + "\n")
        s = summarize(model, cond, rows, results)
        summaries.append(s)
        print(f"[{model}] 재현율 {s['recall_strict']} (주의 포함 {s['recall_lenient']}), "
              f"놓침(문제없음) {s['missed_as_ok']}, 오경보 {s['false_alarm']}, "
              f"근거맞음 {s['reason_correct']}, 오류 {s['errors']}, {s['avg_sec']}초")
        if s["errors"]:
            first = next(x["error"] for x in results if "error" in x)
            print("   첫 오류:", first)

    save_summary(summaries)
    print("\n저장:", SUMMARY)


if __name__ == "__main__":
    main()
