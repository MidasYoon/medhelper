"""실험 2: 에이전트 LLM 바꾸기 — eval/agent_eval.py(질문 29개)를 모델마다 돌려 비교

agent_eval.py 는 고치지 않고 그대로 불러요. 모델은 BEDROCK_MODEL_ID 환경변수로만 바꿔요
(agents/agent.py 가 import 할 때 모델을 만들기 때문에 모델마다 새 프로세스로 실행).

실행 (medhelper 폴더에서):
    python eval/compare/agent_models.py                         # 기본 모델 전부 (동시에)
    python eval/compare/agent_models.py --models apac.amazon.nova-pro-v1:0
    python eval/compare/agent_models.py --one <모델>             # (안에서 쓰는 용도) 모델 하나 실행

결과:
    eval/compare/results/exp2_<모델>.json   agent_eval 의 케이스별 결과 + 토큰
    eval/compare/results/exp2_<모델>.log    실행 출력
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = HERE / "results"

DEFAULT_MODELS = [
    "global.amazon.nova-2-lite-v1:0",          # 지금 서비스 모델
    "apac.amazon.nova-pro-v1:0",
    "global.anthropic.claude-haiku-5-5",
    "global.anthropic.claude-sonnet-5-5",
    "global.anthropic.claude-opus-5-5",
]


def file_name(model):
    return re.sub(r"[^A-Za-z0-9.\-]", "_", model)


def run_one(model):
    """이 프로세스 안에서 agent_eval 을 돌림 (BEDROCK_MODEL_ID 는 이미 설정된 상태)"""
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "eval"))
    sys.stdout.reconfigure(encoding="utf-8")
    from langchain_core.callbacks import get_usage_metadata_callback

    import agent_eval

    out = RESULTS / f"exp2_{file_name(model)}.json"
    sys.argv = ["agent_eval.py", "--out", str(out)]
    start = time.time()
    with get_usage_metadata_callback() as cb:
        agent_eval.main()
    rows = json.loads(out.read_text(encoding="utf-8"))
    usage = {k: {"input": v.get("input_tokens", 0), "output": v.get("output_tokens", 0)} for k, v in cb.usage_metadata.items()}
    out.write_text(json.dumps({"model": model, "total_sec": round(time.time() - start, 1),
                               "usage": usage, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--models", nargs="*", default=DEFAULT_MODELS)
    p.add_argument("--one")
    args = p.parse_args()

    if args.one:
        run_one(args.one)
        return

    RESULTS.mkdir(exist_ok=True)
    procs = []
    for model in args.models:
        env = {**os.environ, "BEDROCK_MODEL_ID": model, "PYTHONIOENCODING": "utf-8"}
        log = (RESULTS / f"exp2_{file_name(model)}.log").open("w", encoding="utf-8")
        procs.append((model, log, subprocess.Popen([sys.executable, __file__, "--one", model],
                                                   cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)))
        print("시작:", model)
    for model, log, proc in procs:
        proc.wait()
        log.close()
        tail = (RESULTS / f"exp2_{file_name(model)}.log").read_text(encoding="utf-8").strip().splitlines()[-1:]
        print(f"끝 ({proc.returncode}): {model}  {tail}")


if __name__ == "__main__":
    main()
