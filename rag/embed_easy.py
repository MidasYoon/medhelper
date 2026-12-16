"""e약은요(drug_texts.source='easy') 임베딩 → FAISS 저장, embedded_at 기록 (03_spec 8-1)

실행 (저장소 루트에서):
    python rag/embed_easy.py --dry-run   DB만 읽고 통계 출력 (Bedrock 호출 없음)
    python rag/embed_easy.py --limit N   고유 본문 N개만 임베딩 → data/faiss_easy/_test
    python rag/embed_easy.py --all       전체 임베딩 → FAISS_PATH 저장 + embedded_at 기록
"""

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path

# python rag/embed_easy.py 로 실행해도 database/, models/ 를 찾도록 루트를 경로에 추가
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sqlalchemy import select, update  # noqa: E402

from database.connection import SessionLocal  # noqa: E402  (.env 로드 포함)
from models.drug_model import DrugText, Product  # noqa: E402

# 호출 제한 (요금 · 거절 방지)
CALL_INTERVAL_SEC = 0.1  # 호출 사이 쉬는 시간
RETRY_WAITS_SEC = (2, 4, 8)  # 실패 시 기다렸다 다시 부르는 시간
PROGRESS_EVERY = 100  # 진행 상황 출력 간격 (고유 본문 기준)

TEST_PATH = ROOT / "data" / "faiss_easy" / "_test"  # --limit 저장 위치

SECTION_KO = {
    "efcy": "효능",
    "use_method": "사용법",
    "atpn_warn": "경고",
    "atpn": "주의사항",
    "intrc": "상호작용",
    "se": "부작용",
    "deposit": "보관법",
}


class EmbedStopped(Exception):
    """재시도를 다 써서 멈춤"""


def load_rows() -> list[dict]:
    # SELECT 만 함
    stmt = (
        select(
            DrugText.item_seq,
            DrugText.section,
            DrugText.body,
            DrugText.content_hash,
            Product.item_name,
        )
        .join(Product, Product.item_seq == DrugText.item_seq)
        .where(DrugText.source == "easy")
        .order_by(DrugText.item_seq, DrugText.section)
    )
    with SessionLocal() as db:
        result = db.execute(stmt).all()

    rows = []
    for item_seq, section, body, content_hash, item_name in result:
        section_ko = SECTION_KO[section]
        rows.append(
            {
                "item_seq": item_seq,
                "section": section,
                "content_hash": content_hash,
                "embed_input": f"{section_ko}: {body}",  # 약 이름 없음 → 같은 본문은 같은 벡터
                "page_content": f"[{item_name}] {section_ko}: {body}",
                "metadata": {
                    "chunk_id": f"{item_seq}:{section}",
                    "item_seq": item_seq,
                    "item_name": item_name,
                    "section": section,
                    "section_ko": section_ko,
                    "content_hash": content_hash,
                },
            }
        )
    return rows


def count_easy_rows() -> int:
    # join 에서 빠진 줄이 있는지 확인용
    with SessionLocal() as db:
        return len(db.execute(select(DrugText.item_seq).where(DrugText.source == "easy")).all())


def group_unique(rows: list[dict]) -> dict[tuple[str, str], list[dict]]:
    # 같은 본문 기준 = (section, content_hash) 쌍. 처음 나온 순서 유지
    groups: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        groups.setdefault((row["section"], row["content_hash"]), []).append(row)
    return groups


def dry_run() -> None:
    rows = load_rows()
    groups = group_unique(rows)
    total_easy = count_easy_rows()

    print(f"전체 줄 수: {len(rows):,}")
    if total_easy != len(rows):
        print(f"  주의: products 에 없는 약이라 빠진 줄 {total_easy - len(rows):,}개")
    print(f"고유 (section, content_hash) 수: {len(groups):,}")

    print("섹션별 줄 수 (줄 / 고유):")
    for section, section_ko in SECTION_KO.items():
        n_rows = sum(1 for r in rows if r["section"] == section)
        n_unique = sum(1 for key in groups if key[0] == section)
        print(f"  {section} ({section_ko}): {n_rows:,} / {n_unique:,}")

    lengths = [len(g[0]["embed_input"]) for g in groups.values()]
    if lengths:
        print("임베딩 입력 글자 수 (고유 본문 기준 = 실제로 보낼 것):")
        print(f"  합계: {sum(lengths):,}")
        print(f"  평균: {sum(lengths) / len(lengths):,.1f}")
        print(f"  최대: {max(lengths):,}")


def embed_one(embeddings, text: str, counter: dict) -> list[float]:
    # 한 번에 하나씩. 실패하면 2초 → 4초 → 8초 기다렸다 다시
    for attempt in range(len(RETRY_WAITS_SEC) + 1):
        counter["calls"] += 1
        try:
            return embeddings.embed_query(text)
        except Exception as e:  # ThrottlingException 등
            if attempt == len(RETRY_WAITS_SEC):
                raise EmbedStopped(f"{type(e).__name__}: {e}") from e
            wait = RETRY_WAITS_SEC[attempt]
            print(f"  호출 실패 ({type(e).__name__}), {wait}초 뒤 다시 ({attempt + 1}/{len(RETRY_WAITS_SEC)})")
            time.sleep(wait)


def embed_and_save(limit: int | None) -> None:
    # Bedrock 쓸 때만 불러옴 (--dry-run 은 필요 없음)
    from botocore.config import Config
    from langchain_aws import BedrockEmbeddings
    from langchain_community.vectorstores import FAISS

    rows = load_rows()
    groups = group_unique(rows)
    keys = list(groups)
    if limit is not None:
        keys = keys[:limit]

    embeddings = BedrockEmbeddings(
        model_id=os.getenv("BEDROCK_EMBEDDING_ID") or "amazon.titan-embed-text-v2:0",
        region_name=os.getenv("AWS_DEFAULT_REGION") or "ap-northeast-2",
        # boto3 자체 재시도는 끔 → 재시도는 embed_one 에서만, 호출 수를 정확히 셈
        config=Config(retries={"max_attempts": 1, "mode": "standard"}),
    )

    counter = {"calls": 0}
    vectors: dict[tuple[str, str], list[float]] = {}
    input_chars = 0
    started = time.time()

    print(f"고유 본문 {len(keys):,}개 임베딩 시작")
    for i, key in enumerate(keys, start=1):
        text = groups[key][0]["embed_input"]
        input_chars += len(text)
        try:
            vectors[key] = embed_one(embeddings, text, counter)
        except EmbedStopped as e:
            print(f"멈춤: {i:,}번째 고유 본문 ({key[0]}, {key[1]})에서 3번 다시 불러도 실패 — {e}")
            print("저장하지 않았고 embedded_at 도 기록하지 않았어요.")
            print(f"Bedrock 호출 수: {counter['calls']:,}")
            sys.exit(1)

        if i % PROGRESS_EVERY == 0:
            print(f"  {i:,} / {len(keys):,} (호출 {counter['calls']:,}, {time.time() - started:,.0f}초)")
        if i < len(keys):
            time.sleep(CALL_INTERVAL_SEC)

    # 벡터를 같이 쓰는 줄까지 펼침
    done_rows = [row for key in keys for row in groups[key]]
    text_embeddings = [(row["page_content"], vectors[(row["section"], row["content_hash"])]) for row in done_rows]
    metadatas = [row["metadata"] for row in done_rows]
    ids = [row["metadata"]["chunk_id"] for row in done_rows]

    store = FAISS.from_embeddings(text_embeddings, embeddings, metadatas=metadatas, ids=ids)
    save_path = TEST_PATH if limit is not None else ROOT / (os.getenv("FAISS_PATH") or "./data/faiss_easy")
    store.save_local(str(save_path))
    elapsed = time.time() - started

    if limit is None:
        # 전체가 성공했을 때만, 벡터를 같이 쓰는 줄까지 전부 지금 시각으로 기록
        now = datetime.now()
        with SessionLocal() as db:
            db.execute(
                update(DrugText),
                [
                    {"item_seq": r["item_seq"], "source": "easy", "section": r["section"], "embedded_at": now}
                    for r in done_rows
                ],
            )
            db.commit()
        print(f"embedded_at 기록: {len(done_rows):,}줄 ({now:%Y-%m-%d %H:%M:%S})")

    print(f"저장 위치: {save_path}")
    print(f"처리 줄 수: {len(done_rows):,}")
    print(f"고유 본문 수: {len(keys):,}")
    print(f"걸린 시간: {elapsed:,.1f}초")
    print(f"입력 글자 수 합계: {input_chars:,}")
    print(f"Bedrock 호출 수: {counter['calls']:,}")


def main() -> None:
    parser = argparse.ArgumentParser(description="e약은요 임베딩 → FAISS 저장 (03_spec 8-1)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="DB만 읽고 통계 출력 (Bedrock 호출 없음)")
    mode.add_argument("--limit", type=int, metavar="N", help="고유 본문 N개만 임베딩 → data/faiss_easy/_test")
    mode.add_argument("--all", action="store_true", help="전체 임베딩 → FAISS_PATH 저장 + embedded_at 기록")
    args = parser.parse_args()

    if args.dry_run:
        dry_run()
    elif args.limit is not None:
        if args.limit < 1:
            parser.error("--limit 은 1 이상")
        embed_and_save(limit=args.limit)
    elif args.all:
        embed_and_save(limit=None)
    else:
        parser.print_help()  # 인자 없으면 사용법만


if __name__ == "__main__":
    main()
