"""Export medhelper's saved RAG results to Amazon Bedrock evaluation JSONL.

python eval/bedrock_eval.py --part retrieval
python eval/bedrock_eval.py --part generation
python eval/bedrock_eval.py --part retrieval --method all

Retrieval is offline; generation calls the fixed Bedrock LLM using the exact
saved passages, not the full medhelper agent. No ground truth is fabricated.
Optional --references points to a reviewed JSON object mapping case IDs to
reference answers. Omit or use empty references for reference-free evaluation.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE_NAMES = {
    "hybrid": ("Hybrid (no rerank)", "medhelper-hybrid"),
    "amazon": ("Amazon Rerank 1.0", "medhelper-hybrid-amazon-rerank"),
    "cohere": ("Cohere Rerank 3.5", "medhelper-hybrid-cohere-rerank"),
}
DEFAULT_MODEL = "global.amazon.nova-2-lite-v1:0"

SYSTEM_PROMPT = """당신은 의약품 정보 검색 평가용 답변 생성기입니다.
제공된 효능 원문에 근거하여 질문과 관련된 의약품 후보만 이름과 근거로 설명하세요.
근거에 없는 약품이나 효능은 추가하지 마세요. 관련 근거가 없으면 확인되지 않았다고 하세요.
복용 권유, 안전성 확정, 진단, 처방, 용량 조언을 하지 마세요.
후보마다 [근거 번호]를 표시하세요. 실제 사용 여부는 약사 또는 의사의 확인이 필요하다고 안내하세요.
한국어로 간결하게 답변하세요."""


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def passage(doc):
    name = str(doc["item_name"])
    return {"name": str(doc["chunk_id"]),
            "content": {"text": f"[{name}] 효능: {doc['body']}"},
            "metadata": {"item_seq": str(doc["item_seq"]), "item_name": name,
                         "section": str(doc["section"]), "rank": str(doc["rank"])}}


def make_turn(question, source, docs, reference=None, answer=None, model=None):
    turn = {"prompt": {"content": [{"text": question}]}}
    if reference:
        turn["referenceResponses"] = [{"content": [{"text": reference}]}]
    results = {"retrievalResults": [passage(d) for d in docs]}
    output = {"knowledgeBaseIdentifier": source}
    if answer is None:
        # Official BYO retrieve-only schema uses retrievedResults.
        output["retrievedResults"] = results
    else:
        # Official BYO retrieve-and-generate schema uses retrievedPassages.
        output.update({"text": answer, "modelIdentifier": model,
                       "retrievedPassages": results})
    turn["output"] = output
    return {"conversationTurns": [turn]}


def atomic_jsonl(path, rows):
    tmp = path.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(path)


def validate_input(data, methods, references):
    pools = {str(p["id"]) for p in data["pools"]}
    if not pools or len(pools) > 1000:
        raise ValueError("질문 수는 1~1000개여야 합니다.")
    for key in methods:
        method, _ = SOURCE_NAMES[key]
        rows = [r for r in data["rows"] if r["method"] == method]
        ids = [str(r["id"]) for r in rows]
        if len(set(ids)) != len(ids) or set(ids) != pools:
            raise ValueError(f"누락 또는 중복 질문: {method}")
        if any(r.get("error") for r in rows):
            raise ValueError(f"검색 실패가 포함됨: {method}. 먼저 Rerank 평가를 다시 실행하세요.")
        if any(not r.get("top") for r in rows):
            raise ValueError(f"검색 문서가 없는 질문: {method}. 빈 결과를 먼저 확인하세요.")
    if references is not None:
        if not isinstance(references, dict):
            raise ValueError("references는 질문 ID를 키로 하는 JSON 객체여야 합니다.")
        for case_id in pools:
            if not isinstance(references.get(case_id), str) or not references[case_id].strip():
                raise ValueError(f"검토된 기준 답변 누락: {case_id}")


def generate_answer(llm, question, docs):
    from langchain_core.messages import HumanMessage, SystemMessage

    evidence = "\n\n".join(f"[근거 {i}] {passage(d)['content']['text']}"
                            for i, d in enumerate(docs, 1))
    user_message = f"[질문]\n{question}\n\n[검색 근거]\n{evidence}"
    msg = llm.invoke([SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_message)])
    answer = msg.content if isinstance(msg.content, str) else "\n".join(
        block.get("text", "") for block in msg.content if isinstance(block, dict) and block.get("text"))
    if not answer.strip():
        raise RuntimeError("LLM이 빈 답변을 반환했습니다.")
    return answer.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--part", choices=["retrieval", "generation", "both"], default="retrieval")
    parser.add_argument("--method", choices=[*SOURCE_NAMES, "all"], default="cohere")
    parser.add_argument("--input", type=Path, default=ROOT / "eval" / "rerank_results" / "rerank_result.json")
    parser.add_argument("--out", type=Path, default=ROOT / "eval" / "bedrock_results")
    parser.add_argument("--references", type=Path, help="reviewed query-ID -> reference answer JSON")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="generation model, not evaluator model")
    args = parser.parse_args()
    data = load_json(args.input)
    methods = list(SOURCE_NAMES) if args.method == "all" else [args.method]
    refs = load_json(args.references) if args.references else None
    validate_input(data, methods, refs)
    args.out.mkdir(parents=True, exist_ok=True)

    llm = None
    if args.part in {"generation", "both"}:
        from dotenv import load_dotenv
        from langchain_aws import ChatBedrockConverse

        load_dotenv(ROOT / ".env")
        llm = ChatBedrockConverse(model=args.model, temperature=0.0, max_tokens=700,
                                  region_name=os.getenv("AWS_DEFAULT_REGION") or "ap-northeast-2")

    for key in methods:
        method, source = SOURCE_NAMES[key]
        rows = [r for r in data["rows"] if r["method"] == method]
        if args.part in {"retrieval", "both"}:
            records = [make_turn(r["search_query"], source, r["top"],
                                 refs[str(r["id"])] if refs else None) for r in rows]
            path = args.out / f"retrieval_{key}.jsonl"
            atomic_jsonl(path, records)
            print(f"{path.name}: {len(records)}건 / Source name: {source}", flush=True)

        if args.part in {"generation", "both"}:
            records, logs = [], []
            for r in rows:
                # Same user query for every compared RAG variant; exact saved evidence differs.
                question = f"{r['query']} 증상에 대한 효능 정보로 어떤 일반의약품 후보가 검색되었나요?"
                started = time.perf_counter()
                try:
                    answer = generate_answer(llm, question, r["top"])
                except Exception as e:
                    raise RuntimeError(f"{method} 질문 {r['id']} 답변 생성 실패: {type(e).__name__}: {e}") from e
                logs.append({"id": r["id"], "question": question, "answer": answer,
                             "seconds": round(time.perf_counter() - started, 4)})
                records.append(make_turn(question, source, r["top"],
                                         refs[str(r["id"])] if refs else None, answer, args.model))
                print(f"{method} / {r['id']} {r['query']} 완료", flush=True)
            path = args.out / f"generation_{key}.jsonl"
            atomic_jsonl(path, records)
            (args.out / f"generation_{key}_log.json").write_text(json.dumps({
                "source": source, "model": args.model, "system_prompt": SYSTEM_PROMPT,
                "references_supplied": refs is not None, "rows": logs}, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"{path.name}: {len(records)}건 / Source name: {source}", flush=True)

    print("기준 답변 포함" if refs else "기준 답변 없음: Context coverage/정답 기반 평가는 사용하지 마세요.")
    print("JSONL은 S3에 직접 업로드해야 합니다. 이 스크립트는 평가 작업을 생성하지 않습니다.")


if __name__ == "__main__":
    main()
