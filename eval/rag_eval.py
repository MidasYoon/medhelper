"""Compare BM25, FAISS and Hybrid retrieval without reranking.

Run from medhelper: python eval/rag_eval.py
Optional manual evaluation: fill relevance (0/1) in rag_labels.csv, then
python eval/rag_eval.py --score-only
Automatic metrics use a keyword proxy, not clinical validation.
"""

import argparse
import csv
import json
import os
import re
import sys
import time
from pathlib import Path
from statistics import mean

METHODS = ("BM25", "FAISS", "Hybrid")
WORDS = {
    "발열": ["발열", "해열"],
    "속쓰림": ["속쓰림", "위산과다"],
    "소화불량": ["소화불량", "체함"],
}


def normalize(text):
    return re.sub(r"\s+", "", text)


def proxy_relevant(query, body):
    return int(any(normalize(w) in normalize(body) for w in WORDS.get(query, [query])))


def metrics(hits, k):
    first = next((i for i, hit in enumerate(hits, 1) if hit), None)
    return {"precision": sum(hits) / k, "hit1": int(first == 1),
            "hit5": int(first is not None), "mrr": 1 / first if first else 0}


def summarize(rows, k, manual=None):
    summary = []
    for method in METHODS:
        selected = [r for r in rows if r["method"] == method]
        valid = [r for r in selected if not r.get("error")]
        scores = []
        for row in valid:
            hits = [manual[(str(row["id"]), d["chunk_id"])] if manual is not None
                    else d["keyword_match"] for d in row["top"]]
            scores.append(metrics(hits, k))
        record = {"method": method, "queries": len(selected), "errors": len(selected) - len(valid)}
        for key in ("precision", "hit1", "hit5", "mrr"):
            record[key] = round(mean(s[key] for s in scores), 4) if scores else None
        record["mean_sec"] = round(mean(r["sec"] for r in valid), 4) if valid else None
        summary.append(record)
    return summary


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def print_summary(summary, k, label):
    print(f"\n{label} (Recall 미산출: 전체 관련 문서 목록 없음)")
    print(f"| 방식 | Precision@{k} | Hit@1 | Hit@{k} | MRR@{k} | 평균 검색 초 | 오류 |")
    def fmt(x):
        return "-" if x is None else f"{x:.4f}"
    for r in summary:
        print(f"| {r['method']} | {fmt(r['precision'])} | {fmt(r['hit1'])} | "
              f"{fmt(r['hit5'])} | {fmt(r['mrr'])} | {fmt(r['mean_sec'])} | {r['errors']} |")


def collect(root, cases_path, out, k):
    sys.path.insert(0, str(root))
    from rag import retriever as R

    cases = json.loads(cases_path.read_text(encoding="utf-8-sig"))
    if not cases or len({str(c["id"]) for c in cases}) != len(cases):
        raise ValueError("질문이 없거나 ID가 중복됩니다.")
    if not 1 <= k <= R.CANDIDATE_K:
        raise ValueError("k는 1 이상 후보 수 이하이어야 합니다.")

    print("FAISS 및 효능 BM25 준비 중 (측정 시간에서 제외)", flush=True)
    store = R._store()
    bm25 = R._bm25("efcy")
    faiss = store.as_retriever(search_kwargs={"k": R.CANDIDATE_K,
        "filter": {"section": "efcy"}, "fetch_k": R.SECTION_FETCH_K})
    methods = {"BM25": bm25.invoke, "FAISS": faiss.invoke,
               "Hybrid": lambda q: R._ensemble_candidates(q, "efcy")}
    rows, pool = [], {}
    for idx, case in enumerate(cases):
        query = case["query"].strip()
        if not query:
            raise ValueError("빈 질문은 사용할 수 없습니다.")
        actual = f"{query}에 사용합니다"
        # Rotate order so the same method is not always first.
        order = METHODS[idx % 3:] + METHODS[:idx % 3]
        for method in order:
            started = time.perf_counter()
            try:
                docs = R._dedupe(methods[method](actual))[:k]
                error = None
            except Exception as exc:
                docs, error = [], f"{type(exc).__name__}: {str(exc)[:200]}"
            elapsed = time.perf_counter() - started
            top = []
            for rank, doc in enumerate(docs, 1):
                m = doc.metadata
                # Exclude product name and section heading from keyword matching.
                body = doc.page_content.split("] ", 1)[-1].split(": ", 1)[-1]
                d = {"rank": rank, "chunk_id": m["chunk_id"], "item_seq": m["item_seq"],
                     "item_name": m["item_name"], "section": m["section"], "body": body,
                     "keyword_match": proxy_relevant(query, body)}
                top.append(d)
                key = (str(case["id"]), d["chunk_id"])
                if key not in pool:
                    pool[key] = {"id": key[0], "query": query, "chunk_id": d["chunk_id"],
                                 "item_name": d["item_name"], "body": body, "relevance": ""}
            rows.append({"id": case["id"], "query": query, "search_query": actual,
                         "method": method, "sec": round(elapsed, 4), "error": error, "top": top})
            print(f"{case['id']} {query} / {method}: {len(top)}건, {elapsed:.3f}초"
                  + (f" / 오류: {error}" if error else ""), flush=True)
    summary = summarize(rows, k)
    result = {"k": k, "section": "efcy", "candidate_k": R.CANDIDATE_K,
              "hybrid_weights": R.ENSEMBLE_WEIGHTS, "rerank": False,
              "embedding_model": os.getenv("BEDROCK_EMBEDDING_ID") or "amazon.titan-embed-text-v2:0",
              "relevance_method": "keyword_proxy", "rows": rows, "summary": summary}
    save_json(out / "rag_result.json", result)
    with (out / "rag_labels.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "query", "chunk_id", "item_name", "body", "relevance"])
        writer.writeheader()
        writer.writerows(pool[k] for k in sorted(pool))
    print_summary(summary, k, "키워드 기반 예비 평가 (임상적 정확성 평가 아님)")
    return 1 if any(r["error"] for r in rows) else 0


def score_only(out):
    result = json.loads((out / "rag_result.json").read_text(encoding="utf-8"))
    manual = {}
    with (out / "rag_labels.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["relevance"].strip() not in {"0", "1"}:
                raise ValueError(f"관련성 미입력: {row['id']} / {row['chunk_id']}")
            manual[(row["id"], row["chunk_id"])] = int(row["relevance"])
    summary = summarize(result["rows"], result["k"], manual)
    save_json(out / "rag_manual_summary.json", summary)
    print_summary(summary, result["k"], "수동 관련성 라벨 평가")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--cases", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--score-only", action="store_true")
    args = parser.parse_args()
    root = args.project_root.resolve()
    out = (args.out or root / "eval" / "rag_results").resolve()
    out.mkdir(parents=True, exist_ok=True)
    if args.score_only:
        return score_only(out)
    return collect(root, args.cases or root / "eval" / "rag_cases.json", out, args.k)


if __name__ == "__main__":
    raise SystemExit(main())
