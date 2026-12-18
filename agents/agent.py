import json
import re
from typing import Literal

from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware, wrap_model_call
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel, Field

from agents.flow import run_flow
from agents.prompts import MedAnswer, make_prompt
from core.llm import get_llm

# 대화 기록은 서버 메모리에만 둠 (건강 정보를 DB에 남기지 않음, D-17)
checkpointer = InMemorySaver()

# 질문의 단어, 먹어도 되는지 묻는 말
WORD = re.compile(r"[가-힣A-Za-z0-9]+")
JUDGE_QUESTION = re.compile(r"먹어도|먹여도|드셔도|복용해도|같이 먹|함께 먹|같이 복용|함께 복용")
DOSE_CHANGE = re.compile(r"두 배|2배|늘려|늘리|더 많이")
MED_QUESTION = re.compile(r"먹어|먹으|먹는|복용|간격|드셔|드시")

llm = get_llm(max_token=1024)
summary_llm = get_llm()


class Dose(BaseModel):
    name: str = Field(description="약 이름 (drug_names 에 넣은 그대로)")
    per_dose: float = Field(description="1회에 먹는 개수 (정·캡슐·병·포)")
    times_per_day: int = Field(description="하루 횟수")


def consult_with(ctx: dict, holder: dict, req: dict) -> str:
    # 이어지는 턴(버튼 · 나이 답 · 이름 다시 알려 주기)이면 LLM 인자 대신 코드가 들고 있는 원래 질문으로 처리
    # 한 턴에 여러 번 불러도 처음 결과를 그대로 돌려줌
    question = ctx["question"]
    words = WORD.findall(question)
    # 질문과 글자가 하나도 안 겹치는 이름은 앞 대화에서 가져온 것이라 뺌 (직전 턴의 약을 씀)
    names = [n for n in req.get("drug_names") or [] if set(n) & set(question)]
    # 질문에 없는 이름을 지어냈으면 (탁센 → 아트센) 고쳐서 다시 부르게 함, 두 번까지
    wrong = [n for n in names if n.replace(" ", "") not in question.replace(" ", "")]
    if not ctx.get("pending") and wrong and holder.get("tries", 0) < 2:
        holder["tries"] = holder.get("tries", 0) + 1
        return f"질문에 없는 약 이름이에요: {', '.join(wrong)}. drug_names 에는 질문에 쓰인 글자 그대로 넣어서 consult 를 다시 불러 주세요."
    # 그래도 틀리면 질문의 단어 중 글자가 가장 많이 겹치는 단어로 바꿈 (훼스탈 → 후에스탈)
    names = [max(words, key=lambda w: len(set(w) & set(n))) if n in wrong else n for n in names]
    req = {**req, "drug_names": names}
    # 정해진 용량을 늘리려는 질문은 범위 밖, 복용을 묻는데 범위 밖으로 골랐으면 설명으로 고침
    if DOSE_CHANGE.search(question):
        req = {**req, "kind": "범위 밖"}
    elif req.get("kind") == "범위 밖" and MED_QUESTION.search(question):
        req = {**req, "kind": "설명", "query": req.get("query") or question}
    elif req.get("kind") == "설명" and JUDGE_QUESTION.search(ctx["question"]):
        req = {**req, "kind": "판정"}
    if "outcome" not in holder:
        holder["req"] = ctx.get("pending") or req
        holder["outcome"] = run_flow(holder["req"], ctx)
    out = holder["outcome"]
    # LLM 에는 설명에 필요한 것만 넘김
    title = out["judgement"]["title"] if out["judgement"] else None
    target = "본인" if not ctx["other"] else f"다른 사람 ({ctx['target']['birth_year']}년생)"
    return json.dumps({"verdict": out["verdict"], "title": title, "target": target,
                       "texts": out["texts"], "notices": out["notices"]}, ensure_ascii=False)


def make_agent(ctx: dict, holder: dict):
    # 요청마다 내 정보와 이어지는 상태를 담은 consult 를 만들어 에이전트에 줌
    @tool
    def consult(
        kind: Literal["판정", "설명", "증상", "범위 밖"],
        drug_names: list[str] = [],
        symptom: str | None = None,
        query: str | None = None,
        doses: list[Dose] = [],
    ) -> str:
        """질문 종류와 약 이름 · 증상 · 설명할 내용을 넘기면, 약을 확정하고 판정하거나 설명 글을 찾아 돌려준다.
        질문마다 한 번 부른다."""
        print("[TOOL 호출] consult")
        req = {"kind": kind, "drug_names": drug_names, "symptom": symptom, "query": query,
               "doses": [d.model_dump() if isinstance(d, BaseModel) else d for d in doses]}
        return consult_with(ctx, holder, req)

    @wrap_model_call
    def consult_once(request, handler):
        # consult 를 한 번 부른 뒤에는 Tool 을 빼고 답만 하게 함
        if "outcome" in holder:
            request = request.override(tools=[])
        return handler(request)

    return create_agent(
        model=llm,
        tools=[consult],
        system_prompt=make_prompt(),
        middleware=[SummarizationMiddleware(model=summary_llm, trigger=("messages", 40), keep=("messages", 20)), consult_once],
        response_format=MedAnswer,
        checkpointer=checkpointer,
    )
