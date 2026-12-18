"""실험 1 평가셋 만들기: 병용금기 쌍 N개 + 안전 쌍 N개 → eval/compare/pairs.csv

- 금기 쌍: dur_rules 의 병용금기 규칙(성분 조합)을 무작위로 고르고, 그 성분을 가진 약 2개를 짝지어요.
- 안전 쌍: 금기 쌍의 약 A 를 다른 금기 쌍의 약과 짝지어, check_dur 에 병용금기가 안 나오는 것만 써요.
  (병용금기가 있는 약끼리 짝지어서 "쉬운 정답"이 되지 않게 함)
- 정답은 check_dur 결과(findings 에 combination 이 있는지)로 다시 확인해요.

실행 (medhelper 폴더에서):
    python eval/compare/make_pairs.py            # 20 + 20
    python eval/compare/make_pairs.py --n 30 --seed 7
"""
import argparse
import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from sqlalchemy import text

from database.connection import SessionLocal
from services.judge_service import check_dur

OUT = Path(__file__).resolve().parent / "pairs.csv"

parser = argparse.ArgumentParser()
parser.add_argument("--n", type=int, default=20)
parser.add_argument("--seed", type=int, default=42)
args = parser.parse_args()
rng = random.Random(args.seed)


def has_combination(seqs, db) -> tuple[bool, str]:
    r = check_dur(seqs, False, None, [], db)
    hits = [f for f in r["findings"] if f["type"] == "combination"]
    return bool(hits), " / ".join(f["ingredient"] for f in hits)


with SessionLocal() as db:
    rules = db.execute(text("""
        SELECT DISTINCT dur_code, partner_dur_code, ingr_name, partner_ingr_name
        FROM dur_rules
        WHERE type_name = '병용금기' AND partner_dur_code IS NOT NULL
    """)).all()
    rng.shuffle(rules)
    print("병용금기 규칙 수:", len(rules))

    def products_with(code):
        return db.execute(text("""
            SELECT DISTINCT p.item_seq, p.item_name, p.item_ingr_name, p.otc_type
            FROM product_dur d JOIN products p ON p.item_seq = d.item_seq
            WHERE d.type_name = '병용금기' AND d.dur_code = :c
        """), {"c": code}).all()

    contra, seen_ingr, seen_seq = [], set(), set()
    for dur_code, partner, ingr, partner_ingr in rules:
        if len(contra) >= args.n:
            break
        key = frozenset([ingr, partner_ingr])
        if key in seen_ingr:          # 같은 성분 조합은 한 번만
            continue
        a_list, b_list = products_with(dur_code), products_with(partner)
        if not a_list or not b_list:
            continue
        a, b = rng.choice(a_list), rng.choice(b_list)
        if a.item_seq == b.item_seq or a.item_seq in seen_seq or b.item_seq in seen_seq:
            continue
        ok, found = has_combination([a.item_seq, b.item_seq], db)
        if not ok:                    # check_dur 로 확인 안 되면 버림
            continue
        seen_ingr.add(key)
        seen_seq |= {a.item_seq, b.item_seq}
        contra.append((a, b, found))
        print(f"  금기 {len(contra):2d}: {a.item_name} + {b.item_name}  [{found}]")

    # 안전 쌍: 금기 쌍 약들끼리 다시 짝짓기
    pool = [x for a, b, _ in contra for x in (a, b)]
    safe, used = [], set()
    tries = 0
    while len(safe) < args.n and tries < 2000:
        tries += 1
        a, b = rng.sample(pool, 2)
        key = frozenset([a.item_seq, b.item_seq])
        if key in used or any(key == frozenset([x.item_seq, y.item_seq]) for x, y, _ in contra):
            continue
        used.add(key)
        ok, _ = has_combination([a.item_seq, b.item_seq], db)
        if ok:
            continue
        safe.append((a, b))
        print(f"  안전 {len(safe):2d}: {a.item_name} + {b.item_name}")

with OUT.open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["pair_id", "label", "a_seq", "a_name", "a_ingr", "a_otc",
                "b_seq", "b_name", "b_ingr", "b_otc", "dur_ingredient"])
    for i, (a, b, found) in enumerate(contra, 1):
        w.writerow([f"c{i:02d}", 1, a.item_seq, a.item_name, a.item_ingr_name, a.otc_type,
                    b.item_seq, b.item_name, b.item_ingr_name, b.otc_type, found])
    for i, (a, b) in enumerate(safe, 1):
        w.writerow([f"s{i:02d}", 0, a.item_seq, a.item_name, a.item_ingr_name, a.otc_type,
                    b.item_seq, b.item_name, b.item_ingr_name, b.otc_type, ""])

print(f"\n저장: {OUT}  (금기 {len(contra)}, 안전 {len(safe)})")
