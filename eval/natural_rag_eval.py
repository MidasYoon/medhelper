"""Natural-language RAG comparison using project retriever and saved evaluation format.

Run from MedHelper:
  python eval/natural_rag_eval.py --limit 2
  python eval/natural_rag_eval.py
  python eval/natural_rag_eval.py --mode normalized
Bedrock calls incur usage charges. Does not alter production indexes or settings.
"""
import argparse
import csv
import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from statistics import mean

from rag_eval import metrics
from rerank_eval import make_reranker

ROOT = Path(__file__).resolve().parent.parent
METHODS = ("hybrid", "amazon", "cohere")
MODELS = {"amazon": "amazon.rerank-v1:0", "cohere": "cohere.rerank-v3-5:0"}
K = 5


def norm(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).casefold()


def relevant(case, body):
    return int(any(norm(w) in norm(body) for w in case["keywords"]))


def serialize(doc, rank, case, score=None):
    m = doc.metadata
    body = doc.page_content.split("] ", 1)[-1].split(": ", 1)[-1]
    return {
        "rank": rank, "chunk_id": str(m.get("chunk_id", "")),
        "item_seq": str(m.get("item_seq", "")), "item_name": str(m.get("item_name", "")),
        "section": str(m.get("section", "")), "text": doc.page_content,
        "body": body, "rerank_score": score, "keyword_match": relevant(case, body),
    }


def source_name(mode, method):
    return f"medhelper-natural-{mode}-{method}"


def jsonl_row(row, mode, method):
    # Keep the *same original user utterance* as evaluator prompt in both modes.
    # The normalized mode is an oracle symptom-query control, not an agent extraction test.
    passages = [
        {"content": {"text": d["text"]}, "metadata": {
            "item_seq": d["item_seq"], "item_name": d["item_name"],
            "section": d["section"], "rank": str(d["rank"])}}
        for d in row["top"]
    ]
    return {"conversationTurns": [{
        "prompt": {"content": [{"text": row["query"]}]},
        "output": {"knowledgeBaseIdentifier": source_name(mode, method),
                   "retrievedResults": {"retrievalResults": passages}}
    }]}


def run(mode, cases, R, rerankers, out, region):
    out.mkdir(parents=True, exist_ok=True)
    rows, pools, labels = [], [], {}
    for i, case in enumerate(cases):
        raw = case["query"]
        actual = raw if mode == "raw" else f'{case["symptom"]}에 사용합니다'
        start = time.perf_counter()
        candidates, retrieval_error = [], None
        try:
            candidates = R._dedupe(R._ensemble_candidates(actual, "efcy"))
            if not candidates:
                raise ValueError("Empty Hybrid candidate pool")
        except Exception as exc:
            retrieval_error = f"{type(exc).__name__}: {str(exc)[:260]}"
        retrieval_sec = time.perf_counter() - start
        pools.append({"id": case["id"], "candidate_count": len(candidates),
                      "search_query": actual, "error": retrieval_error})
        order = ["hybrid"] + (["cohere", "amazon"] if i % 2 else ["amazon", "cohere"])
        for method in order:
            top, error = [], retrieval_error
            start = time.perf_counter()
            if error is None:
                try:
                    if method == "hybrid":
                        top = [serialize(d, rank, case) for rank, d in enumerate(candidates[:K], 1)]
                    else:
                        ranked = rerankers[method].rerank(candidates, actual, top_n=min(K, len(candidates)))
                        top = [serialize(candidates[x["index"]], rank, case, float(x["relevance_score"]))
                               for rank, x in enumerate(ranked[:K], 1)]
                    if not top:
                        raise ValueError("No retrieved results")
                except Exception as exc:
                    top, error = [], f"{type(exc).__name__}: {str(exc)[:260]}"
            rerank_sec = time.perf_counter() - start if method != "hybrid" else 0
            row = {"id": case["id"], "query": raw, "symptom": case["symptom"],
                   "search_query": actual, "method": method, "model_id": MODELS.get(method),
                   "candidate_count": len(candidates), "retrieval_sec": round(retrieval_sec, 6),
                   "rerank_sec": round(rerank_sec, 6),
                   "total_sec": round(retrieval_sec + rerank_sec, 6),
                   "error": error, "top": top}
            if error is None:
                row.update(metrics([d["keyword_match"] for d in top], K))
                for d in top:
                    key = (case["id"], d["chunk_id"] or d["text"])
                    if key not in labels:
                        labels[key] = {"id": case["id"], "query": raw, "symptom": case["symptom"],
                                       "chunk_id": d["chunk_id"], "item_name": d["item_name"],
                                       "body": d["body"], "keyword_match": d["keyword_match"],
                                       "manual_relevance": ""}
            rows.append(row)
            print(f'[{mode}] {case["id"]:02d} {method}: {len(top)} docs, {row["total_sec"]:.3f}s'
                  + (f" ERROR {error}" if error else ""), flush=True)

    summary = []
    for method in METHODS:
        group = [r for r in rows if r["method"] == method]
        valid = [r for r in group if r["error"] is None]
        s = {"mode": mode, "method": method, "queries": len(group),
             "success": len(valid), "errors": len(group) - len(valid)}
        for key in ("precision", "hit1", "hit5", "mrr"):
            s[key] = round(mean(r[key] for r in valid), 4) if valid else None
        for key in ("retrieval_sec", "rerank_sec", "total_sec"):
            s[f"mean_{key}"] = round(mean(r[key] for r in valid), 4) if valid else None
        summary.append(s)

        # Export only complete datasets; never silently remove failed queries.
        path = out / f"retrieval_{method}.jsonl"
        if len(valid) == len(cases):
            with path.open("w", encoding="utf-8", newline="\n") as f:
                for row in sorted(valid, key=lambda x: x["id"]):
                    f.write(json.dumps(jsonl_row(row, mode, method), ensure_ascii=False) + "\n")
            print(f"Bedrock input: {path} | source: {source_name(mode, method)}")
        else:
            print(f"WARNING: {method}: dataset not exported; {s['errors']} errors. Do NOT upload old files.")
            # Invalidate old export explicitly to avoid accidental use of stale results.
            if path.exists():
                path.unlink()

    report = {"mode": mode, "region": region, "section": "efcy", "k": K,
              "rerank_cutoff": None, "relevance_method": "keyword_proxy",
              "normalized_control": "human-curated symptom, not actual agent extraction",
              "queries": cases, "pools": pools, "rows": rows, "summary": summary}
    (out / "natural_rag_result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out / "natural_rag_summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    with (out / "natural_rag_labels.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "query", "symptom", "chunk_id", "item_name",
                                              "body", "keyword_match", "manual_relevance"])
        writer.writeheader()
        writer.writerows(labels.values())
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return int(any(r["error"] for r in rows))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", choices=("raw", "normalized", "both"), default="raw")
    p.add_argument("--limit", type=int)
    p.add_argument("--region", default="ap-northeast-1")
    p.add_argument("--timeout", type=float, default=10.0)
    args = p.parse_args()
    cases = json.loads((ROOT / "eval" / "rag_natural_cases.json").read_text(encoding="utf-8-sig"))
    if not cases or len({c["id"] for c in cases}) != len(cases):
        raise ValueError("Missing or duplicate case IDs")
    for c in cases:
        if not c["query"].strip() or not c["symptom"].strip() or not c["keywords"]:
            raise ValueError(f"Invalid case: {c}")
        if any(not norm(w) for w in c["keywords"]):
            raise ValueError(f"Empty relevance keyword: {c}")
    if args.limit is not None:
        if not 1 <= args.limit <= len(cases):
            p.error("--limit must be 1 to case count")
        cases = cases[:args.limit]
    sys.path.insert(0, str(ROOT))
    from rag import retriever as R
    print("Preparing existing FAISS and BM25 (excluded from timings).", flush=True)
    R._store()
    R._bm25("efcy")
    rerankers = {m: make_reranker(model, args.region, args.timeout) for m, model in MODELS.items()}
    modes = ["raw", "normalized"] if args.mode == "both" else [args.mode]
    base = ROOT / "eval" / "natural_rag_results"
    if args.limit is not None:
        base = base / f"smoke_{args.limit}"
    status = 0
    for mode in modes:
        status |= run(mode, cases, R, rerankers, base / mode, args.region)
    return status


if __name__ == "__main__":
    raise SystemExit(main())

