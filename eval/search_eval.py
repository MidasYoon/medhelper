"""검색 평가 (04_plan 7장 5 🅲): 질문 20개로 Recall@5 · Recall@1

.venv\\Scripts\\python.exe eval/search_eval.py

- eval/search_cases.csv 를 읽어 retriever.search 를 직접 부름 (Tool 의 판정 · 후보 자르기는 거치지 않음)
  - drug 12줄: retriever.search(question, item_seq=item_seq, k=5) → item_seq · section 이 정답과 같은 글이 있으면 맞음
  - symptom 8줄: retriever.search(question, section="efcy", k=5) → text 에 answer_words 중 하나라도 있으면 맞음
- hit@5 = 상위 5개 안에 맞는 글, hit@1 = 1위가 맞는 글. 결과가 5개보다 적으면(Rerank 기준 0.1) 그대로 채점
- "Rerank 실패" 경고가 찍히면 fallback 칸에 Y
- Bedrock 호출 (aws login 필요): 한 번 돌리면 Rerank 20번(질문마다 1번), 임베딩 8번(symptom 질문만)
"""

import csv
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rag import retriever  # noqa: E402

CASES_PATH = ROOT / "eval" / "search_cases.csv"
K = 5


class _Recorder(logging.Handler):
    """rag.retriever 로그를 모아 둠 (폴백 · Rerank 호출 세기)"""

    def __init__(self):
        super().__init__(level=logging.INFO)
        self.messages = []

    def emit(self, record):
        self.messages.append(record.getMessage())


def _count_embeddings(counter: list) -> None:
    # FAISS 가 질문을 임베딩할 때마다 세기 (서버 코드는 그대로, 이 실행 안에서만)
    emb = retriever._store().embedding_function
    original = emb.embed_query

    def counted(text):
        counter.append(text)
        return original(text)

    object.__setattr__(emb, "embed_query", counted)


def _is_hit(case: dict, result: dict) -> bool:
    if case["type"] == "drug":
        return result["item_seq"] == case["item_seq"] and result["section"] == case["section"]
    words = [w for w in case["answer_words"].split(";") if w]
    return any(w in result["text"] for w in words)


def _short(result: dict) -> str:
    return f"{result['item_name']} · {result['section']} · {result['score']}"


def main() -> None:
    with open(CASES_PATH, encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    recorder = _Recorder()
    log = logging.getLogger("rag.retriever")
    log.setLevel(logging.INFO)
    log.addHandler(recorder)

    print("검색 준비 중 (FAISS · BM25)...")
    retriever.warmup()
    embed_calls = []
    _count_embeddings(embed_calls)

    started = time.time()
    rows = []
    print("id | type | hit@1 | hit@5 | 결과 수 | fallback | 1위 (item_name · section · score)")
    for case in cases:
        before = len(recorder.messages)
        if case["type"] == "drug":
            results = retriever.search(case["question"], item_seq=case["item_seq"], k=K)
        else:
            results = retriever.search(case["question"], section="efcy", k=K)
        new_logs = recorder.messages[before:]
        fallback = any(m.startswith("Rerank 실패") for m in new_logs)
        reranked = sum(m.startswith("Rerank 점수") for m in new_logs)

        hits = [_is_hit(case, r) for r in results[:K]]
        hit5 = int(any(hits))
        hit1 = int(bool(hits) and hits[0])
        rows.append({"case": case, "hit1": hit1, "hit5": hit5, "fallback": fallback, "rerank": reranked or fallback})

        top = _short(results[0]) if results else "(결과 없음)"
        print(f"{case['id']} | {case['type']} | {hit1} | {hit5} | {len(results)} | {'Y' if fallback else 'N'} | {top}")
        if hit5 == 0 or (case["type"] == "drug" and hit1 == 0):
            for rank, r in enumerate(results[:K], start=1):
                mark = "*" if hits[rank - 1] else " "
                print(f"     {mark}{rank}. {_short(r)}")

    elapsed = time.time() - started
    print()
    print("== 요약 ==")
    for name, group in (("전체", rows), ("drug", [r for r in rows if r["case"]["type"] == "drug"]), ("symptom", [r for r in rows if r["case"]["type"] == "symptom"])):
        n = len(group)
        h5 = sum(r["hit5"] for r in group)
        h1 = sum(r["hit1"] for r in group)
        print(f"{name} Recall@5 = {h5}/{n} = {h5 / n:.2f}, Recall@1 = {h1}/{n} = {h1 / n:.2f}")
    print(f"fallback {sum(r['fallback'] for r in rows)}개")
    print(f"Bedrock 호출: Rerank {sum(1 for r in rows if r['rerank'])}번, 임베딩 {len(embed_calls)}번")
    print(f"검색 시간: {elapsed:.1f}초 (준비 시간 빼고)")


if __name__ == "__main__":
    main()
