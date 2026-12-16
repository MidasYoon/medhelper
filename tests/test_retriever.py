"""검색 테스트 (03_spec 4-5, 4-6, 12장)

pytest tests/test_retriever.py -v
python tests/test_retriever.py

1 · 2번은 Bedrock 을 부름 (aws login 필요). 3 · 4번은 Bedrock · DB · 판정 코드 없이 가짜로 돌림.
"""

import json
import sys
import types
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import retriever  # noqa: E402
from tools import search_tools  # noqa: E402

# 가짜 검색 결과 (약 3개, 점수 순)
_FAKE_RESULTS = [
    {"chunk_id": "A:efcy", "item_seq": "A", "item_name": "가약", "section": "efcy", "score": 0.6, "text": "[가약] 효능: 발열에 사용합니다."},
    {"chunk_id": "B:efcy", "item_seq": "B", "item_name": "나약", "section": "efcy", "score": 0.5, "text": "[나약] 효능: 발열에 사용합니다."},
    {"chunk_id": "C:efcy", "item_seq": "C", "item_name": "다약", "section": "efcy", "score": 0.4, "text": "[다약] 효능: 발열에 사용합니다."},
]
_FAKE_LEVELS = {"A": "caution", "B": "confirmed", "C": "unknown"}


class _FakeSession:
    pass


@contextmanager
def _fake_symptom_env(search_calls: list):
    """retriever.search · SessionLocal · services.judge_service 를 가짜로 바꿨다가 되돌림"""

    def fake_search(query, item_seq=None, section=None, k=5):
        search_calls.append({"query": query, "item_seq": item_seq, "section": section, "k": k})
        return list(_FAKE_RESULTS)

    def fake_check_dur(item_seqs, pregnant, birth_year, conditions, db):
        level = _FAKE_LEVELS[item_seqs[0]]
        return {"level": level, "title": f"{level} 제목"}

    fake_judge = types.ModuleType("services.judge_service")
    fake_judge.check_dur = fake_check_dur

    @contextmanager
    def fake_session_local():
        yield _FakeSession()

    import services

    saved_search, saved_session = retriever.search, search_tools.SessionLocal
    saved_module = sys.modules.get("services.judge_service")
    saved_attr = getattr(services, "judge_service", None)
    retriever.search = fake_search
    search_tools.SessionLocal = fake_session_local
    sys.modules["services.judge_service"] = fake_judge
    services.judge_service = fake_judge
    try:
        yield
    finally:
        retriever.search, search_tools.SessionLocal = saved_search, saved_session
        if saved_module is None:
            sys.modules.pop("services.judge_service", None)
        else:
            sys.modules["services.judge_service"] = saved_module
        if saved_attr is None:
            delattr(services, "judge_service")
        else:
            services.judge_service = saved_attr


def test_section_filter():
    results = retriever.search("발열에 사용합니다", section="efcy", k=5)
    assert len(results) >= 1
    assert all(r["section"] == "efcy" for r in results)


def test_item_seq_filter():
    results = retriever.search("몇 시간 간격으로 먹어?", item_seq="202106092", k=3)
    assert results, "결과 0개"
    assert results[0]["chunk_id"] == "202106092:use_method"


def test_symptom_excludes_confirmed():
    with _fake_symptom_env([]):
        out = json.loads(search_tools.search_by_symptom.invoke({"symptom": "발열", "pregnant": True}))
    assert out["status"] == "candidates"
    assert [c["item_seq"] for c in out["candidates"]] == ["A", "C"]  # B(confirmed) 빠짐, 점수 순
    assert out["excluded"] == 1
    assert out["notices"] == ["내 정보 기준으로 확정 판정이 나온 약 1개는 뺐어요."]
    assert out["candidates"][0] == {"item_seq": "A", "item_name": "가약", "score": 0.6, "level": "caution", "title": "caution 제목"}


def test_symptom_query_shape():
    calls = []
    with _fake_symptom_env(calls):
        search_tools.search_by_symptom.invoke({"symptom": "발열"})
    assert len(calls) == 1
    assert calls[0]["query"] == "발열에 사용합니다"
    assert calls[0]["section"] == "efcy"
    assert calls[0]["k"] == 10


if __name__ == "__main__":
    tests = [test_section_filter, test_item_seq_filter, test_symptom_excludes_confirmed, test_symptom_query_shape]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except Exception as e:
            failed += 1
            print(f"FAIL {t.__name__}: {type(e).__name__}: {e}")
    print(f"{len(tests) - failed}/{len(tests)} 통과")
    sys.exit(1 if failed else 0)
