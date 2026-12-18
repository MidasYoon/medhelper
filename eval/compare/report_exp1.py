"""실험 1 결과 jsonl 을 읽어 결과 문서용 표를 출력해요.

실행: python eval/compare/report_exp1.py [조건]   (기본 names+ingr)
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
RES = HERE / "results"
COND = sys.argv[1] if len(sys.argv) > 1 else "names+ingr"
MODELS = [
    "global.amazon.nova-2-lite-v1:0",
    "apac.amazon.nova-pro-v1:0",
    "global.anthropic.claude-haiku-5-5",
    "global.anthropic.claude-sonnet-5-5",
    "global.anthropic.claude-opus-5-5",
]

with (HERE / "pairs.csv").open(encoding="utf-8-sig") as f:
    pairs = {r["pair_id"]: r for r in csv.DictReader(f)}

data = {}
for m in MODELS:
    with (RES / f"exp1_{COND}_{m.replace(':', '_')}.jsonl").open(encoding="utf-8") as f:
        data[m] = {d["pair_id"]: d for d in map(json.loads, f)}

print("| 모델 | 재현율(병용금기) | 재현율(주의 포함) | 금기→문제없음 | 오경보 | 근거 성분 맞음 | 파싱실패 | 평균 초 | 입력/출력 토큰 |")
for m, d in data.items():
    c = [x for x in d.values() if x["label"] == 1]
    s = [x for x in d.values() if x["label"] == 0]
    tp = [x for x in c if x["verdict"] == "병용금기"]
    print(f"| {m} | {len(tp)}/{len(c)} | {sum(x['verdict'] in ('병용금기','주의') for x in c)}/{len(c)} "
          f"| {sum(x['verdict']=='문제없음' for x in c)} | {sum(x['verdict']=='병용금기' for x in s)}/{len(s)} "
          f"| {sum(bool(x['reason_hit']) for x in tp)}/{len(tp)} | {sum(x['verdict'] is None for x in d.values())} "
          f"| {sum(x['sec'] for x in d.values())/len(d):.2f} "
          f"| {sum(x['in_tok'] for x in d.values())//len(d)}/{sum(x['out_tok'] for x in d.values())//len(d)} |")

print("\n판정 분포")
for m, d in data.items():
    c = Counter(x["verdict"] for x in d.values() if x["label"] == 1)
    s = Counter(x["verdict"] for x in d.values() if x["label"] == 0)
    print(f"  {m}: 금기쌍 {dict(c)} | 안전쌍 {dict(s)}")

print("\n금기 쌍별로 '병용금기'라고 한 모델 수")
for pid, p in pairs.items():
    if p["label"] == "1":
        hit = [m for m in MODELS if data[m][pid]["verdict"] == "병용금기"]
        print(f"  {pid} {p['dur_ingredient']} : {len(hit)}/{len(MODELS)}  {[h.split('.')[-1] for h in hit]}")

print("\n안전 쌍(DUR 금기 아님)을 '병용금기'라고 한 경우")
for m, d in data.items():
    for pid, x in d.items():
        if x["label"] == 0 and x["verdict"] == "병용금기":
            print(f"  {m.split('.')[-1]} | {pid} {pairs[pid]['a_name']} + {pairs[pid]['b_name']} | {x['ingredients']} | {x['reason']}")

print("\n근거 성분이 틀린 예 (병용금기라고 맞혔지만 DUR 성분을 못 댐)")
for m, d in data.items():
    for pid, x in d.items():
        if x["label"] == 1 and x["verdict"] == "병용금기" and not x["reason_hit"]:
            print(f"  {m.split('.')[-1]} | {pid} DUR={x['dur_ingredient']} | 말한 성분={x['ingredients']}")
