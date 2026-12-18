"""Compare existing Titan V2 vectors with Cohere V3 on the same efcy chunks."""
import argparse
import csv
import json
import sys
import time
from pathlib import Path
from statistics import mean

import faiss
import numpy as np
from rag_eval import metrics, proxy_relevant

ROOT = Path(__file__).resolve().parent.parent
TITAN = "amazon.titan-embed-text-v2:0"
COHERE = "cohere.embed-multilingual-v3"


def unit(vectors):
    a = np.ascontiguousarray(vectors, dtype=np.float32)
    if a.ndim != 2 or a.shape[1] != 1024 or not np.isfinite(a).all():
        raise ValueError("Invalid embedding shape or values")
    if np.any(np.linalg.norm(a, axis=1) == 0):
        raise ValueError("Zero embedding")
    faiss.normalize_L2(a)
    return a


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", action="store_true", help="Call Bedrock (billable)")
    p.add_argument("--region", default="ap-northeast-1")
    args = p.parse_args()
    sys.path.insert(0, str(ROOT))
    from rag import retriever as R
    store = R._store()
    model_id = getattr(store.embedding_function, "model_id", None)
    if model_id != TITAN or store.index.d != 1024:
        raise ValueError(f"Expected Titan V2 / 1024; found {model_id} / {store.index.d}")

    selected = []
    excluded = []
    for pos, doc_id in sorted(store.index_to_docstore_id.items()):
        doc = store.docstore.search(doc_id)
        if doc.metadata.get("section") != "efcy":
            continue
        # V3 has a 512-token limit. Keep short passages, no silent truncation.
        if not doc.page_content.strip() or len(doc.page_content) > 400:
            excluded.append(str(doc_id))
            continue
        selected.append((pos, doc))
    print(f"Total vectors: {store.index.ntotal}")
    print(f"Efficacy chunks: {len(selected) + len(excluded)}")
    print(f"Eligible (1-400 chars): {len(selected)}; excluded: {len(excluded)}")
    if not args.run:
        print("Inspection only. No new embeddings requested.")
        return
    if len(selected) < 5:
        raise ValueError("Not enough eligible documents")

    import boto3
    from botocore.config import Config
    client = boto3.client("bedrock-runtime", region_name=args.region,
                         config=Config(retries={"mode": "standard", "total_max_attempts": 4}))

    def invoke(model, payload):
        response = client.invoke_model(modelId=model, contentType="application/json",
                                       accept="application/json", body=json.dumps(payload))
        return json.loads(response["body"].read())

    def titan_query(q):
        return invoke(TITAN, {"inputText": q, "dimensions": 1024, "normalize": True})["embedding"]

    def cohere(texts, mode):
        data = invoke(COHERE, {"texts": texts, "input_type": mode, "truncate": "NONE"})
        return data["embeddings"]

    # Read existing Titan vectors, not re-embedding the corpus.
    titan = unit([store.index.reconstruct(int(pos)) for pos, _ in selected])
    texts = [doc.page_content for _, doc in selected]
    started = time.perf_counter()
    vectors = []
    for start in range(0, len(texts), 32):
        batch = texts[start:start + 32]
        result = cohere(batch, "search_document")
        if len(result) != len(batch):
            raise ValueError("Cohere returned wrong batch size")
        vectors.extend(result)
        print(f"Cohere documents: {len(vectors)}/{len(texts)}", flush=True)
    build_sec = time.perf_counter() - started
    indexes = {}
    for model, vectors in [(TITAN, titan), (COHERE, unit(vectors))]:
        index = faiss.IndexFlatIP(1024)
        index.add(vectors)
        indexes[model] = index

    cases = json.loads((ROOT / "eval" / "rag_cases.json").read_text(encoding="utf-8-sig"))
    rows = []
    for i, case in enumerate(cases):
        symptom = case["query"].strip()
        q = f"{symptom}에 사용합니다"
        order = [TITAN, COHERE] if i % 2 == 0 else [COHERE, TITAN]
        for model in order:
            start = time.perf_counter()
            v = titan_query(q) if model == TITAN else cohere([q], "search_query")[0]
            v = unit([v])
            embedding_sec = time.perf_counter() - start
            start = time.perf_counter()
            scores, ids = indexes[model].search(v, len(selected))
            top, seen = [], set()
            for score, j in zip(scores[0], ids[0]):
                if j < 0:
                    continue
                doc = selected[int(j)][1]
                key = doc.metadata.get("content_hash") or doc.page_content
                if key in seen:
                    continue
                seen.add(key)
                body = doc.page_content.split("] ", 1)[-1].split(": ", 1)[-1]
                top.append({"rank": len(top) + 1, "metadata": doc.metadata,
                            "body": body, "cosine": float(score),
                            "keyword_match": proxy_relevant(symptom, body)})
                if len(top) == 5:
                    break
            search_sec = time.perf_counter() - start
            rows.append({"id": case["id"], "query": q, "model": model,
                         "embedding_sec": embedding_sec, "search_sec": search_sec,
                         "total_sec": embedding_sec + search_sec, "top": top,
                         **metrics([d["keyword_match"] for d in top], 5)})
            print(f"{symptom} / {model}: {len(top)} results, {embedding_sec + search_sec:.3f}s")

    summary = []
    for model in (TITAN, COHERE):
        same = [r for r in rows if r["model"] == model]
        summary.append({"model": model, "queries": len(same), **{
            k: round(mean(r[k] for r in same), 4) for k in
            ("precision", "hit1", "hit5", "mrr", "embedding_sec", "search_sec", "total_sec")}})
    out = ROOT / "eval" / "embedding_results"
    out.mkdir(parents=True, exist_ok=True)
    result = {"region": args.region, "corpus": "efcy", "corpus_size": len(selected),
              "max_chars": 400, "excluded_doc_ids": excluded, "similarity": "cosine",
              "k": 5, "relevance_method": "keyword_proxy", "titan_vectors_reused": True,
              "cohere_document_embedding_sec": build_sec, "rows": rows, "summary": summary}
    (out / "embedding_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    with (out / "embedding_summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
