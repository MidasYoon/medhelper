"""Compare two Bedrock rerankers using exactly the same Hybrid candidates.

Run from medhelper: python eval/rerank_eval.py
No rerank score cutoff is applied. No fallback hides model failures.
Keyword-based relevance is a preliminary proxy, not clinical validation.
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path
from statistics import mean

from rag_eval import metrics, proxy_relevant

ROOT = Path(__file__).resolve().parent.parent
MODELS = {
    "Amazon Rerank 1.0": "amazon.rerank-v1:0",
    "Cohere Rerank 3.5": "cohere.rerank-v3-5:0",
}
BASELINE = "Hybrid (no rerank)"
METHODS = (BASELINE, *MODELS)


def make_reranker(model_id, region, timeout):
    from botocore.config import Config
    from langchain_aws import BedrockRerank

    return BedrockRerank(
        model_arn=f"arn:aws:bedrock:{region}::foundation-model/{model_id}",
        region_name=region,
        config=Config(connect_timeout=timeout, read_timeout=timeout,
                      retries={"total_max_attempts": 1}),
    )


def serialize(doc, rank, query, score=None):
    m = doc.metadata
    body = doc.page_content.split("] ", 1)[-1].split(": ", 1)[-1]
    return {"rank": rank, "chunk_id": m["chunk_id"], "item_seq": m["item_seq"],
            "item_name": m["item_name"], "section": m["section"], "body": body,
            "score": score, "keyword_match": proxy_relevant(query, body)}


def summarize(rows, k):
    summary = []
    for method in METHODS:
        selected = [r for r in rows if r["method"] == method]
        valid = [r for r in selected if r["error"] is None]
        scores = [metrics([d["keyword_match"] for d in r["top"]], k) for r in valid]
        s = {"method": method, "queries": len(selected), "success": len(valid),
             "errors": len(selected) - len(valid)}
        for key in ("precision", "hit1", "hit5", "mrr"):
            s[key] = round(mean(x[key] for x in scores), 4) if scores else None
        for key in ("retrieval_sec", "rerank_sec", "total_sec"):
            s[f"mean_{key}"] = round(mean(r[key] for r in valid), 4) if valid else None
        s["rerank_over_service_timeout"] = sum(r["over_service_timeout"] for r in valid)
        summary.append(s)
    return summary


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def run(root, cases_path, out, k, timeout, region):
    sys.path.insert(0, str(root))
    from rag import retriever as R

    if k != 5:
        raise ValueError("이 실험의 평가지표는 Top-5로 고정합니다.")
    cases = json.loads(cases_path.read_text(encoding="utf-8-sig"))
    if not cases or len({str(c["id"]) for c in cases}) != len(cases):
        raise ValueError("질문이 없거나 ID가 중복됩니다.")
    region = region or os.getenv("BEDROCK_RERANK_REGION") or "ap-northeast-1"
    service_timeout = R._rerank_timeout()
    print("FAISS & BM25 준비 중 (측정에서 제외)", flush=True)
    R._store()
    R._bm25("efcy")

    rerankers, init_errors = {}, {}
    for label, model_id in MODELS.items():
        try:
            rerankers[label] = make_reranker(model_id, region, timeout)
        except Exception as e:
            init_errors[label] = f"{type(e).__name__}: {str(e)[:200]}"

    rows, pools = [], []
    for idx, case in enumerate(cases):
        symptom = case["query"].strip()
        if not symptom:
            raise ValueError("빈 질문은 사용할 수 없습니다.")
        q = f"{symptom}에 사용합니다"
        start = time.perf_counter()
        try:
            candidates = R._dedupe(R._ensemble_candidates(q, "efcy"))
            retrieval_error = None
        except Exception as e:
            candidates, retrieval_error = [], f"{type(e).__name__}: {str(e)[:200]}"
        retrieval_sec = time.perf_counter() - start
        pools.append({"id": case["id"], "query": q,
                      "candidate_ids": [d.metadata["chunk_id"] for d in candidates],
                      "candidate_count": len(candidates), "error": retrieval_error})

        # Alternate model order to reduce first-call ordering bias.
        order = list(MODELS)
        if idx % 2:
            order.reverse()
        for method in [BASELINE, *order]:
            start = time.perf_counter()
            top = []
            error = retrieval_error
            if error is None:
                try:
                    if method == BASELINE:
                        top = [serialize(d, i, symptom) for i, d in enumerate(candidates[:k], 1)]
                    elif method in init_errors:
                        error = init_errors[method]
                    elif candidates:
                        ranked = rerankers[method].rerank(candidates, q, top_n=min(k, len(candidates)))
                        # Use the ordering returned by the reranker, with no score cutoff.
                        top = [serialize(candidates[r["index"]], i, symptom,
                                         float(r["relevance_score"]))
                               for i, r in enumerate(ranked[:k], 1)]
                except Exception as e:
                    top, error = [], f"{type(e).__name__}: {str(e)[:200]}"
            rerank_sec = time.perf_counter() - start if method != BASELINE else 0.0
            row = {"id": case["id"], "query": symptom, "search_query": q, "method": method,
                   "model_id": MODELS.get(method), "candidate_count": len(candidates),
                   "retrieval_sec": round(retrieval_sec, 4), "rerank_sec": round(rerank_sec, 4),
                   "total_sec": round(retrieval_sec + rerank_sec, 4),
                   "over_service_timeout": bool(method != BASELINE and candidates and rerank_sec > service_timeout),
                   "error": error, "top": top}
            rows.append(row)
            print(f"{case['id']} {symptom} / {method}: {len(top)}건, {row['total_sec']:.3f}초"
                  + (f" / 오류: {error}" if error else ""), flush=True)

    summary = summarize(rows, k)
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "rerank_result.json", {"k": k, "section": "efcy", "region": region,
        "candidate_k": R.CANDIDATE_K, "hybrid_weights": R.ENSEMBLE_WEIGHTS,
        "embedding_model": os.getenv("BEDROCK_EMBEDDING_ID") or "amazon.titan-embed-text-v2:0",
        "rerank_models": MODELS, "score_cutoff": None, "fallback": False,
        "read_connect_timeout_sec": timeout, "service_timeout_sec": service_timeout,
        "relevance_method": "keyword_proxy", "pools": pools, "rows": rows, "summary": summary})
    with (out / "rerank_summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    print("\n키워드 기반 예비 평가 (Recall 미산출)")
    print("| 방식 | Precision@5 | Hit@1 | Hit@5 | MRR@5 | Rerank 초 | 총 초 | 오류 |")
    def fmt(v):
        return "-" if v is None else f"{v:.4f}"
    for s in summary:
        print(f"| {s['method']} | {fmt(s['precision'])} | {fmt(s['hit1'])} | {fmt(s['hit5'])} | "
              f"{fmt(s['mrr'])} | {fmt(s['mean_rerank_sec'])} | {fmt(s['mean_total_sec'])} | {s['errors']} |")
    return int(any(r["error"] for r in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=ROOT)
    parser.add_argument("--cases", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--region")
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args()
    root = args.project_root.resolve()
    return run(root, args.cases or root / "eval" / "rag_cases.json",
               args.out or root / "eval" / "rerank_results", 5, args.timeout, args.region)


if __name__ == "__main__":
    raise SystemExit(main())
