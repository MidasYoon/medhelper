"""e약은요 검색 (03_spec 4-5, 8-2)

BM25 + FAISS → EnsembleRetriever(0.5/0.5) → 필터 → content_hash 합치기 → Rerank → 폴백
"""

import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

logger = logging.getLogger(__name__)

# 12-16 실험: 증상 질문 5개 × 2모양, S3(후보 50 · 0.3:0.7)가 상위 5개 25/25 로 가장 좋음
CANDIDATE_K = 50  # BM25 · FAISS 후보 수 (각각)
ENSEMBLE_WEIGHTS = [0.3, 0.7]  # BM25, FAISS (12-16 실험 S3)
SECTION_FETCH_K = 2000  # section 필터 때 FAISS 가 먼저 가져올 수 (필터 뒤 후보를 채우려고)
# 12-16 실험: Cohere 정답 1위 0.15 ~ 0.65, 엉뚱한 글 0.08 ~ 0.10 → 0.1
RERANK_MIN_SCORE = 0.1  # 이 점수 미만은 버림, item_seq 없을 때만 (D-33)
RRF_C = 60  # 폴백 점수 = 1 / (RRF_C + 순위). EnsembleRetriever 기본 c 와 같음

SECTIONS = ("efcy", "use_method", "atpn_warn", "atpn", "intrc", "se", "deposit")

_rerank_pool = ThreadPoolExecutor(max_workers=2)  # Rerank 시간 제한용


@lru_cache(maxsize=1)
def _embeddings():
    from langchain_aws import BedrockEmbeddings

    # embed_easy.py 와 같은 모델 · 지역
    return BedrockEmbeddings(
        model_id=os.getenv("BEDROCK_EMBEDDING_ID") or "amazon.titan-embed-text-v2:0",
        region_name=os.getenv("AWS_DEFAULT_REGION") or "ap-northeast-2",
    )


@lru_cache(maxsize=1)
def _store():
    from langchain_community.vectorstores import FAISS

    path = ROOT / (os.getenv("FAISS_PATH") or "./data/faiss_easy")
    # 우리가 만든 인덱스라 역직렬화 허용
    return FAISS.load_local(str(path), _embeddings(), allow_dangerous_deserialization=True)


def _all_docs() -> list[Document]:
    # BM25 문서는 FAISS docstore 에서 꺼냄 (DB 안 읽음)
    store = _store()
    return [store.docstore.search(store.index_to_docstore_id[i]) for i in range(store.index.ntotal)]


@lru_cache(maxsize=1)
def _morphs():
    from mecab import MeCab

    return MeCab().morphs


@lru_cache(maxsize=len(SECTIONS) + 1)
def _bm25(section: str | None):
    from langchain_community.retrievers import BM25Retriever

    # section 별로 한 번 만들어 캐시 (None = 전체)
    docs = [d for d in _all_docs() if section is None or d.metadata["section"] == section]
    return BM25Retriever.from_documents(docs, preprocess_func=_morphs(), k=CANDIDATE_K)


@lru_cache(maxsize=1)
def _reranker():
    from botocore.config import Config
    from langchain_aws import BedrockRerank

    region = os.getenv("BEDROCK_RERANK_REGION") or "ap-northeast-1"
    # 12-16 실험: amazon.rerank-v1:0 은 1위 점수가 0.0001 ~ 0.02 로 구분이 안 돼 Cohere 로 바꿈
    model_id = os.getenv("BEDROCK_RERANK_ID") or "cohere.rerank-v3-5:0"
    timeout = _rerank_timeout()
    return BedrockRerank(
        model_arn=f"arn:aws:bedrock:{region}::foundation-model/{model_id}",
        region_name=region,
        # 늦으면 바로 폴백으로 가도록 boto3 재시도 끔
        config=Config(connect_timeout=timeout, read_timeout=timeout, retries={"max_attempts": 1}),
    )


def _rerank_timeout() -> float:
    return float(os.getenv("RERANK_TIMEOUT_SEC") or 2)


def _ensemble_candidates(query: str, section: str | None) -> list[Document]:
    from langchain_classic.retrievers import EnsembleRetriever

    search_kwargs = {"k": CANDIDATE_K}
    if section is not None:
        search_kwargs |= {"filter": {"section": section}, "fetch_k": SECTION_FETCH_K}
    ensemble = EnsembleRetriever(
        retrievers=[_bm25(section), _store().as_retriever(search_kwargs=search_kwargs)],
        weights=ENSEMBLE_WEIGHTS,
    )
    return ensemble.invoke(query)


def _drug_candidates(item_seq: str, section: str | None) -> list[Document]:
    # item_seq 가 있으면 그 약의 문서(최대 7개)를 docstore 에서 바로 꺼냄
    store = _store()
    docs = []
    for sec in SECTIONS if section is None else (section,):
        doc = store.docstore.search(f"{item_seq}:{sec}")
        if isinstance(doc, Document):
            docs.append(doc)
    return docs


def _dedupe(docs: list[Document]) -> list[Document]:
    # content_hash 가 같은 문서는 하나만 (앞에 나온 것)
    seen, out = set(), []
    for doc in docs:
        h = doc.metadata["content_hash"]
        if h not in seen:
            seen.add(h)
            out.append(doc)
    return out


def _to_result(doc: Document, score: float) -> dict:
    m = doc.metadata
    return {
        "chunk_id": m["chunk_id"],
        "item_seq": m["item_seq"],
        "item_name": m["item_name"],
        "section": m["section"],
        "score": round(float(score), 4),
        "text": doc.page_content,
    }


def _rerank(inputs: dict) -> list[dict]:
    query, docs, k = inputs["query"], inputs["docs"], inputs["k"]
    future = _rerank_pool.submit(_reranker().rerank, docs, query, top_n=k)
    ranked = future.result(timeout=_rerank_timeout())  # 넘으면 TimeoutError → 폴백
    # ranked = [{"index": 후보 번호, "relevance_score": 점수}, ...] 점수 높은 순

    logger.info("Rerank 점수 (기준 적용 전): %s", [(docs[r["index"]].metadata["chunk_id"], round(r["relevance_score"], 4)) for r in ranked])
    min_score = inputs["min_score"]
    kept = [r for r in ranked if r["relevance_score"] >= min_score]
    if ranked and not kept:
        logger.warning(
            "Rerank 기준(%.2f) 때문에 결과 0개 (최고 점수 %.4f, 질문: %s)",
            min_score, ranked[0]["relevance_score"], query,
        )
    return [_to_result(docs[r["index"]], r["relevance_score"]) for r in kept]


def _fallback(inputs: dict) -> list[dict]:
    # Rerank 실패 · 지연 → 합치기 결과 상위 k개, 점수는 순위 기준 1 / (60 + 순위)
    error = inputs.get("error")
    if isinstance(error, (FutureTimeout, TimeoutError)):
        reason = f"시간 초과 {_rerank_timeout():.1f}초"
    else:
        reason = f"{type(error).__name__}: {str(error)[:200]}"
    logger.warning("Rerank 실패 (%s) → 합치기 결과 상위 %d개 사용", reason, inputs["k"])
    return [_to_result(d, 1 / (RRF_C + rank)) for rank, d in enumerate(inputs["docs"][: inputs["k"]], start=1)]


_rerank_chain = RunnableLambda(_rerank).with_fallbacks([RunnableLambda(_fallback)], exception_key="error")


def warmup() -> None:
    # 서버 켤 때 한 번: FAISS 불러오기 + BM25 만들기 (첫 검색이 20초 넘게 걸려서). Bedrock 호출 없음
    started = time.time()
    _store()
    _bm25(None)
    _bm25("efcy")
    logger.info("검색 준비 끝: %.1f초 (FAISS 문서 %d개)", time.time() - started, _store().index.ntotal)


def search(query: str, item_seq: str | None = None, section: str | None = None, k: int = 5) -> list[dict]:
    if section is not None and section not in SECTIONS:
        raise ValueError(f"section 은 {SECTIONS} 중 하나")

    if item_seq is not None:
        candidates = _drug_candidates(item_seq, section)  # BM25 · FAISS 생략
    else:
        candidates = _ensemble_candidates(query, section)

    docs = _dedupe(candidates)
    logger.info("후보 %d개 → 같은 글 합치기 후 %d개 (Rerank 전)", len(candidates), len(docs))
    if not docs:
        return []

    min_score = 0.0 if item_seq is not None else RERANK_MIN_SCORE  # 약 번호 검색은 기준 없음 (D-33)
    return _rerank_chain.invoke({"query": query, "docs": docs, "k": k, "min_score": min_score})
