"""search_drugs 결과 눈으로 확인하는 임시 스크립트 (커밋하지 않음).

실행 (medhelper 폴더에서):
    python eval/try_dur.py
    python eval/try_dur.py 196800036 202106092
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # 프로젝트 모듈 찾기
sys.stdout.reconfigure(encoding="utf-8")                         # 한글 깨짐 방지

from database.connection import SessionLocal
from database.drug_db import search_drugs

item_seqs = sys.argv[1:] or ["196800036", "202106092"]           # 판콜에이, 타이레놀정500

with SessionLocal() as db:
    rows = search_drugs(item_seqs, db)

print("조회한 약:", item_seqs)
print("전체 행 수:", len(rows))

# search_drugs 결과의 한 행 = (DurRule, ProductDur)
print("\n[약 x DUR 종류별 개수]")
counts = Counter((dur.item_seq, dur.type_name) for rule, dur in rows)
for (seq, type_name), n in sorted(counts.items()):
    print(f"  {seq}  {type_name:<10} {n}")

print("\n[앞 5행 예시]")
for rule, dur in rows[:5]:
    print(f"  {dur.item_seq} | {dur.type_name} | {rule.ingr_name} | 등급={rule.grade} | {(rule.content or '')[:30]}")
