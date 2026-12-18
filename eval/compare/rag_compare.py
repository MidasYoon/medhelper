"""실험 3: RAG — 검색 방식 비교 + 답변 충실도 (LLM 채점)

rag/retriever.py 는 고치지 않고, 안의 부품(_bm25, _store, _dedupe, _reranker)을 불러 조합만 바꿔요.

[1] 검색 (--part retrieval)
    질문: 팀 search_cases.csv 20개 + 증상 24개 × 2가지 말투
          - template : 도구가 실제로 보내는 꼴 "두통에 사용합니다"
          - natural  : 사용자가 쓸 법한 말 "머리가 지끈지끈 아파"
    방식 (증상 질문, section=efcy, 상위 5개):
          A BM25만 / B FAISS만 / C Ensemble 0.5:0.5 / D Ensemble 0.3:0.7 (서비스 후보)
          E D + Rerank (지금 서비스, 점수 0.1 미만 버림) / F FAISS + Rerank / G E 에서 점수 기준 뺌
    약 번호 질문(drug 12개): 그 약 글 최대 7개를 고정 순서 vs Rerank
    지표: Hit@1, Hit@5, MRR@5, Precision@5 (맞는 글 = answer_words 중 하나가 들어 있음), 시간

[2] 답변 (--part answer)
    natural 증상 질문 24개 × 방식 A, D, E, G 의 상위 5개 글로 Nova 2 Lite 가 답을 쓰고,
    Claude Sonnet 4.6 이 채점: 충실도(근거에 있는 말만 했나) · 답 관련성 · 쓸모 있는 근거 수

실행 (medhelper 폴더에서):
    python eval/compare/rag_compare.py --part retrieval
    python eval/compare/rag_compare.py --part answer
"""
import argparse
import csv
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

import logging  # noqa: E402

logging.disable(logging.WARNING)

from rag import retriever as R  # noqa: E402

RESULTS = HERE / "results"
K = 5

# (증상 대표말, 맞는 글 단어들, 사용자 말투)
SYMPTOMS = [
    ("발열", "발열;해열", "몸에서 열이 펄펄 나"),
    ("두통", "두통", "머리가 지끈지끈 아파"),
    ("콧물", "콧물", "콧물이 줄줄 흘러"),
    ("기침", "기침", "기침이 계속 나와"),
    ("속쓰림", "속쓰림;위산과다", "밥 먹고 나면 속이 쓰려"),
    ("소화불량", "소화불량;체함", "체한 것 같고 소화가 안 돼"),
    ("근육통", "근육통", "운동하고 나서 온몸이 쑤셔"),
    ("변비", "변비", "며칠째 화장실을 못 갔어"),
    ("설사", "설사", "배탈 나서 설사를 해"),
    ("가래", "가래;거담", "목에 가래가 끼어"),
    ("인후통", "인후통;목의 통증", "목이 따끔따끔 아파"),
    ("코막힘", "코막힘", "코가 꽉 막혀서 숨쉬기 힘들어"),
    ("치통", "치통", "이가 욱신거려"),
    ("생리통", "생리통;월경통", "생리할 때 배가 너무 아파"),
    ("멀미", "멀미", "차 타면 속이 울렁거려"),
    ("무좀", "무좀", "발가락 사이가 가렵고 껍질이 벗겨져"),
    ("여드름", "여드름", "얼굴에 뾰루지가 많이 났어"),
    ("두드러기", "두드러기;가려움", "피부가 빨갛게 부어오르고 가려워"),
    ("구내염", "구내염", "입안이 헐었어"),
    ("화상", "화상", "뜨거운 물에 데었어"),
    ("눈의 피로", "눈의 피로;충혈", "눈이 뻑뻑하고 빨개"),
    ("치질", "치질", "항문이 아프고 피가 나"),
    ("타박상", "타박상", "넘어져서 멍이 들었어"),
    ("요통", "요통", "허리가 아파"),
]


def cases():
    with (ROOT / "eval" / "search_cases.csv").open(encoding="utf-8", newline="") as f:
        team = list(csv.DictReader(f))
    out = [{**c, "set": "team"} for c in team]
    for i, (word, answers, natural) in enumerate(SYMPTOMS, 1):
        out.append({"id": f"t{i:02d}", "type": "symptom", "set": "template", "question": f"{word}에 사용합니다",
                    "answer_words": answers})
        out.append({"id": f"n{i:02d}", "type": "symptom", "set": "natural", "question": natural,
                    "answer_words": answers})
    return out


def is_hit(case, doc):
    if case["type"] == "drug":
        return doc.metadata["item_seq"] == case["item_seq"] and doc.metadata["section"] == case["section"]
    return any(w in doc.page_content for w in case["answer_words"].split(";") if w)


# ---------- 검색 방식 ----------
def _faiss():
    return R._store().as_retriever(search_kwargs={"k": R.CANDIDATE_K, "filter": {"section": "efcy"},
                                                  "fetch_k": R.SECTION_FETCH_K})


def _ensemble(q, w):
    from langchain_classic.retrievers import EnsembleRetriever

    return EnsembleRetriever(retrievers=[R._bm25("efcy"), _faiss()], weights=w).invoke(q)


_slept = [0.0]  # 재시도로 기다린 시간 (검색 시간에서 뺌)


def _rerank(q, docs, min_score):
    # 서비스 Reranker 는 재시도를 끄고 폴백하지만, 평가는 Rerank 결과 자체를 봐야 해서
    # ThrottlingException 이면 기다렸다 다시 부름
    for attempt in range(6):
        try:
            ranked = R._reranker().rerank(docs, q, top_n=K)
            break
        except Exception as e:
            if "Throttling" not in type(e).__name__ + str(e) or attempt == 5:
                raise
            wait = 2 ** attempt
            _slept[0] += wait
            time.sleep(wait)
    return [docs[r["index"]] for r in ranked if r["relevance_score"] >= min_score]


SYMPTOM_METHODS = {
    "A BM25": lambda q: R._dedupe(R._bm25("efcy").invoke(q))[:K],
    "B FAISS": lambda q: R._dedupe(_faiss().invoke(q))[:K],
    "C Ens 0.5:0.5": lambda q: R._dedupe(_ensemble(q, [0.5, 0.5]))[:K],
    "D Ens 0.3:0.7": lambda q: R._dedupe(_ensemble(q, R.ENSEMBLE_WEIGHTS))[:K],
    "E D+Rerank (서비스)": lambda q: _rerank(q, R._dedupe(_ensemble(q, R.ENSEMBLE_WEIGHTS)), R.RERANK_MIN_SCORE),
    "F FAISS+Rerank": lambda q: _rerank(q, R._dedupe(_faiss().invoke(q)), R.RERANK_MIN_SCORE),
    "G D+Rerank 기준없음": lambda q: _rerank(q, R._dedupe(_ensemble(q, R.ENSEMBLE_WEIGHTS)), 0.0),
}
DRUG_METHODS = {
    "고정 순서": lambda c: R._drug_candidates(c["item_seq"], None)[:K],
    "Rerank (서비스)": lambda c: _rerank(c["question"], R._drug_candidates(c["item_seq"], None), 0.0),
}


def score(case, docs):
    hits = [is_hit(case, d) for d in docs]
    first = next((i for i, h in enumerate(hits) if h), None)
    return {"hit1": int(bool(hits) and hits[0]), "hit5": int(any(hits)),
            "rr": 0 if first is None else 1 / (first + 1),
            "p5": sum(hits) / K, "n": len(docs)}


def run_retrieval():
    print("검색 준비 중 (FAISS · BM25)...")
    R.warmup()
    R._bm25("efcy")
    rows = []
    for case in cases():
        methods = DRUG_METHODS if case["type"] == "drug" else SYMPTOM_METHODS
        for name, fn in methods.items():
            t, _slept[0] = time.perf_counter(), 0.0
            try:
                docs = fn(case) if case["type"] == "drug" else fn(case["question"])
                err = None
            except Exception as e:  # Rerank 접근 오류 등
                docs, err = [], f"{type(e).__name__}: {str(e)[:120]}"
            sec = time.perf_counter() - t - _slept[0]
            rows.append({"id": case["id"], "set": case["set"], "type": case["type"], "question": case["question"],
                         "method": name, "sec": round(sec, 3), "error": err, **score(case, docs),
                         "top": [{"item_name": d.metadata["item_name"], "section": d.metadata["section"],
                                  "text": d.page_content[:300]} for d in docs]})
        print(" ", case["id"], case["question"])
    (RESULTS / "exp3_retrieval.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    report_retrieval(rows)


def report_retrieval(rows):
    def table(group_rows, methods, title):
        print(f"\n### {title}")
        print("| 방식 | Hit@1 | Hit@5 | MRR@5 | Precision@5 | 평균 결과 수 | 평균 초 | 오류 |")
        for m in methods:
            rs = [r for r in group_rows if r["method"] == m]
            if not rs:
                continue
            n = len(rs)
            print(f"| {m} | {sum(r['hit1'] for r in rs)}/{n} | {sum(r['hit5'] for r in rs)}/{n} "
                  f"| {sum(r['rr'] for r in rs) / n:.3f} | {sum(r['p5'] for r in rs) / n:.3f} "
                  f"| {sum(r['n'] for r in rs) / n:.1f} | {sum(r['sec'] for r in rs) / n:.2f} "
                  f"| {sum(bool(r['error']) for r in rs)} |")

    table([r for r in rows if r["set"] == "team" and r["type"] == "symptom"], SYMPTOM_METHODS, "팀 증상 질문 8개")
    table([r for r in rows if r["set"] == "template"], SYMPTOM_METHODS, "증상 24개 · 도구 말투 (X에 사용합니다)")
    table([r for r in rows if r["set"] == "natural"], SYMPTOM_METHODS, "증상 24개 · 사용자 말투")
    table([r for r in rows if r["type"] == "drug"], DRUG_METHODS, "약 번호 질문 12개 (팀)")

    print("\n### 사용자 말투에서 방식별 Hit@1 이 갈린 질문")
    for case_id in sorted({r["id"] for r in rows if r["set"] == "natural"}):
        rs = {r["method"]: r for r in rows if r["id"] == case_id}
        hits = [rs[m]["hit1"] for m in SYMPTOM_METHODS]
        if len(set(hits)) > 1:
            print(f"  {case_id} {rs['A BM25']['question']} : " + " ".join(f"{m.split()[0]}={h}" for m, h in zip(SYMPTOM_METHODS, hits)))


# ---------- 답변 (LLM 채점) ----------
ANSWER_METHODS = ["A BM25", "D Ens 0.3:0.7", "E D+Rerank (서비스)", "G D+Rerank 기준없음"]

GEN_PROMPT = """당신은 일반의약품 안내 도우미입니다. 아래 [근거]에 있는 내용만 써서 질문에 답하세요.
근거에 없는 약 이름·효능·용법은 쓰지 마세요. 알맞은 약이 근거에 없으면 "찾지 못했어요"라고 답하세요.
3~5문장으로, 추천할 만한 약 이름과 그 이유(근거의 효능)를 말하세요.

[질문] {q}

[근거]
{ctx}"""

JUDGE_PROMPT = """당신은 RAG 답변 채점자입니다. 질문, 검색된 근거, 답변을 보고 채점하세요.

[질문] {q}

[근거]
{ctx}

[답변]
{a}

채점 기준
- faithfulness (1~5): 답변의 모든 주장이 근거에 있는가. 근거에 없는 약 이름·효능을 지어내면 낮게.
- answer_relevance (1~5): 질문한 증상에 맞는 약을 안내했는가.
- useful_contexts (0~5): 근거 5개 중 질문 증상에 실제로 쓰는 약의 글 수.
- unsupported: 근거에 없는 주장 목록 (없으면 빈 목록)

JSON 하나만 출력: {{"faithfulness": n, "answer_relevance": n, "useful_contexts": n, "unsupported": [...]}}"""


def _llm(model_id, max_tokens):
    import os

    from langchain_aws import ChatBedrockConverse

    return ChatBedrockConverse(model=model_id, region_name=os.getenv("AWS_DEFAULT_REGION", "ap-northeast-2"),
                               max_tokens=max_tokens, temperature=0.0)


def _text(msg):
    return msg.content if isinstance(msg.content, str) else "".join(
        c.get("text", "") for c in msg.content if isinstance(c, dict))


def run_answer():
    rows = json.loads((RESULTS / "exp3_retrieval.json").read_text(encoding="utf-8"))
    gen, judge = _llm("global.amazon.nova-2-lite-v1:0", 600), _llm("global.anthropic.claude-sonnet-4-6", 800)
    jobs = [r for r in rows if r["set"] == "natural" and r["method"] in ANSWER_METHODS]

    def work(r):
        ctx = "\n".join(f"[{i}] {d['item_name']}: {d['text']}" for i, d in enumerate(r["top"], 1)) or "(없음)"
        try:
            answer = _text(gen.invoke(GEN_PROMPT.format(q=r["question"], ctx=ctx)))
            raw = _text(judge.invoke(JUDGE_PROMPT.format(q=r["question"], ctx=ctx, a=answer)))
            m = re.search(r"\{.*\}", raw, re.S)
            grade = json.loads(m.group(0)) if m else {}
        except Exception as e:
            answer, grade = None, {"error": f"{type(e).__name__}: {str(e)[:150]}"}
        return {"id": r["id"], "question": r["question"], "method": r["method"], "answer": answer, **grade}

    with ThreadPoolExecutor(6) as ex:
        out = list(ex.map(work, jobs))
    (RESULTS / "exp3_answer.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n### 답변 채점 (사용자 말투 24개, 생성 Nova 2 Lite / 채점 Claude Sonnet 4.6)")
    print("| 방식 | 충실도 (1~5) | 답 관련성 (1~5) | 쓸모 있는 근거 (0~5) | 지어낸 주장 있는 답 | 오류 |")
    for m in ANSWER_METHODS:
        rs = [x for x in out if x["method"] == m and "error" not in x and "faithfulness" in x]
        n = max(len(rs), 1)
        print(f"| {m} | {sum(x['faithfulness'] for x in rs) / n:.2f} | {sum(x['answer_relevance'] for x in rs) / n:.2f} "
              f"| {sum(x['useful_contexts'] for x in rs) / n:.2f} | {sum(bool(x.get('unsupported')) for x in rs)}/{len(rs)} "
              f"| {sum(1 for x in out if x['method'] == m) - len(rs)} |")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--part", choices=["retrieval", "answer", "report"], required=True)
    a = p.parse_args()
    if a.part == "retrieval":
        run_retrieval()
    elif a.part == "answer":
        run_answer()
    else:
        report_retrieval(json.loads((RESULTS / "exp3_retrieval.json").read_text(encoding="utf-8")))
