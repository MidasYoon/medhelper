"""check_dur 를 바로 불러서 결과를 보는 임시 스크립트 (커밋하지 않음).

실행 (medhelper 폴더에서):
    python eval/try_check_dur.py
    python eval/try_check_dur.py 196800036 202106092
    python eval/try_check_dur.py 196800036 202106092 --pregnant --birth 1958 --cond 고혈압 당뇨

옵션
    --pregnant         임신 중
    --birth 1958       출생연도
    --cond 고혈압 ...   지병 (여러 개 가능)
"""
import argparse
import json
from collections import Counter
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # 프로젝트 모듈 찾기
sys.stdout.reconfigure(encoding="utf-8")                         # 한글 깨짐 방지

from database.connection import SessionLocal
from services.judge_service import check_dur, search_dur

parser = argparse.ArgumentParser()
parser.add_argument("item_seqs", nargs="*", default=["196800036", "202106092"])  # 판콜에이, 타이레놀정500
parser.add_argument("--pregnant", action="store_true")
parser.add_argument("--birth", type=int, default=None)
parser.add_argument("--cond", nargs="*", default=[])
args = parser.parse_args()

print("입력:", args.item_seqs, "| 임신:", args.pregnant, "| 출생연도:", args.birth, "| 지병:", args.cond)
print("-" * 40)

with SessionLocal() as db:
    result = check_dur(args.item_seqs, args.pregnant, args.birth, args.cond, db)
    dur_rows = search_dur(args.item_seqs, db)   # 세션이 열린 with 안에서 조회

print("-" * 40)
print("[DB에서 가져온 DUR]  행 수:", len(dur_rows))

# 같은 (약, 종류, 성분, 등급)은 한 줄로 묶어서 몇 번 나왔는지 보여 줌
summary = Counter((dur.item_seq, dur.type_name, rule.ingr_name, rule.grade) for rule, dur in dur_rows)
for (seq, type_name, ingr, grade), n in sorted(summary.items()):
    print(f"  {seq} | {type_name} | {ingr} | 등급={grade} | x{n}")

print("-" * 40)
print("[check_dur 결과]")
if isinstance(result, (dict, list)):
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
else:
    print(repr(result))
