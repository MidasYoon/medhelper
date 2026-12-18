"""실험 2 결과(exp2_*.json)를 읽어 결과 문서용 표를 출력해요.

실행: python eval/compare/report_exp2.py
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
RES = Path(__file__).resolve().parent / "results"

data = {}
for path in sorted(RES.glob("exp2_*.json")):
    d = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(d, dict) and "rows" in d:
        data[d["model"]] = d

print("| 모델 | 통과 | 경고 케이스 | 오류 답 | 케이스 평균 초 | 전체 초 | 입력 토큰 | 출력 토큰 |")
for m, d in data.items():
    rows = d["rows"]
    tok_in = sum(u["input"] for u in d["usage"].values())
    tok_out = sum(u["output"] for u in d["usage"].values())
    print(f"| {m} | {sum(r['status'] == 'PASS' for r in rows)}/{len(rows)} | {sum(bool(r['warns']) for r in rows)} "
          f"| {sum(any(f.startswith('오류 답') for f in r['fails']) for r in rows)} "
          f"| {sum(r['sec'] for r in rows) / len(rows):.1f} | {d['total_sec']} | {tok_in:,} | {tok_out:,} |")

print("\n실패 이유 종류 (모델별)")
for m, d in data.items():
    kinds = Counter()
    for r in d["rows"]:
        for f in r["fails"]:
            kinds[f.split(":")[0].split(" (")[0]] += 1
    print(f"  {m}: {dict(kinds)}")

print("\n질문별 결과 (P 통과 / F 실패 / w 경고)")
nos = [r["no"] for r in next(iter(data.values()))["rows"]]
print("| no | " + " | ".join(m.split(".")[-1][:16] for m in data) + " | 질문 |")
for i, no in enumerate(nos):
    cells = []
    for d in data.values():
        r = d["rows"][i]
        cells.append(("P" if r["status"] == "PASS" else "F") + ("w" if r["warns"] else ""))
    q = next(iter(data.values()))["rows"][i]["question"]
    print(f"| {no} | " + " | ".join(cells) + f" | {q[:40]} |")

print("\n실패 상세")
for m, d in data.items():
    for r in d["rows"]:
        if r["fails"]:
            print(f"  {m.split('.')[-1]} | {r['no']} | {r['verdict']} | {'; '.join(r['fails'])[:150]}")
