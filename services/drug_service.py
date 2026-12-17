import re
from decimal import Decimal
from pathlib import Path

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from models.drug_model import DrugText, DurRule, Product, ProductDur, ProductIngredient
from schemas.auth_schema import Profile
from schemas.chat_schema import Finding
from schemas.drug_schema import DrugDetail, DrugSearchResponse, Ingredient
from services import name_resolver  # database.drug_db.search 와 이름이 겹쳐서 모듈 이름을 붙여 부름

# 섹션 순서: 효능 · 사용법 · 경고 · 주의사항 · 상호작용 · 부작용 · 보관법
SECTION_ORDER = ["efcy", "use_method", "atpn_warn", "atpn", "intrc", "se", "deposit"]
CONDITION_SECTIONS = ["atpn_warn", "atpn", "intrc"]  # 지병 문장을 찾는 곳 (5-4)
MAX_SENTENCES_PER_CONDITION = 2
HIGHLIGHT_CONTEXT_CHARS = 20  # 지병 단어 앞뒤로 인용할 글자 수 (5-4 quote 방식)
SHORT_SENTENCE_CHARS = 40  # 이보다 짧은 문장은 자르지 않고 그대로

# DUR type_name → Finding.type, level (상세 화면은 정보. 5-2 · 5-3 기준. 병용금기는 넣지 않음)
DUR_TYPES = {
    "임부금기": ("pregnancy", "confirmed"),
    "특정연령대금기": ("age", "confirmed"),
    "노인주의": ("elderly", "caution"),
    "투여기간주의": ("duration", "caution"),
    "효능군중복": ("efficacy_duplicate", "caution"),
    "용량주의": ("daily_max", "caution"),  # Finding.type 에 용량주의가 없어 daily_max 로 씀
}

# D-05
NO_EASY_NOTICE = "쉬운 설명과 지병 관련 주의 정보가 없어요. 복용 전에 의사·약사와 상담하세요"

CONDITION_KEYWORDS_PATH = Path(__file__).resolve().parent.parent / "data" / "condition_keywords.yaml"
_EMPTY_CONTENT = {"", "-", "_"}


def search(q: str, db: Session) -> DrugSearchResponse:
    # 약 이름 찾기는 🅱 resolve_drug (4-1) 결과를 그대로 씀. search_logs 기록은 하지 않음
    result = name_resolver.resolve_drug(q, db)
    return DrugSearchResponse(
        status=result["status"],
        item_seq=result.get("item_seq"),
        item_name=result.get("item_name"),
        candidates=result.get("candidates", [])[:3],
    )


def _qnt_text(qnt: Decimal | None) -> str | None:
    # 500.000000 → "500", 2.500000 → "2.5"
    if qnt is None:
        return None
    return format(qnt.normalize(), "f")


def _content(text: str | None) -> str | None:
    # 사유가 비었거나 "-", "_" 이면 없음. 앞의 "- " 는 뗌
    if text is None:
        return None
    text = text.strip()
    if text in _EMPTY_CONTENT:
        return None
    return text.lstrip("-_ ").strip() or None


def _dur_detail(r) -> str:
    # 성분 이름 + 숫자 + 사유를 한 줄로
    reason = _content(r.content)
    if r.type_name == "임부금기":
        text = f"{r.ingr_name}: 임부금기 {r.grade}" if r.grade else f"{r.ingr_name}: 임부금기"
    elif r.type_name == "특정연령대금기":
        age = r.age_base or f"{r.age_limit}{r.age_unit or ''} {r.age_cmp or ''}".strip()
        text = f"{r.ingr_name}: {age} 복용 금지"
    elif r.type_name == "노인주의":
        text = f"{r.ingr_name}: 65세 이상 주의"
    elif r.type_name == "투여기간주의":
        text = f"{r.ingr_name}: 최대 {r.max_days}일까지 복용" if r.max_days else f"{r.ingr_name}: 투여 기간 주의"
    elif r.type_name == "효능군중복":
        text = f"{r.ingr_name}: {r.effect_name} 계열 (같은 계열 약과 겹치지 않게 주의)"
        reason = None  # 사유 칸은 효능군 이름 설명이라 뺌
    else:  # 용량주의
        # max_qty_raw 는 "아세트아미노펜 4,000밀리그램" 처럼 성분 이름으로 시작해서 그 부분을 뗌
        raw = (r.max_qty_raw or "").removeprefix(r.ingr_name or "").strip()
        text = f"{r.ingr_name}: 하루 최대 {raw}" if raw else f"{r.ingr_name}: 용량 주의"
        if reason:
            return f"{text} ({reason})"
        return text
    return f"{text}. 사유: {reason}" if reason else text


def _dur_findings(item_seq: str, db: Session) -> list[Finding]:
    # products → product_dur → dur_rules (4칸 조인, example_queries 3번). 병용금기 제외
    rows = db.execute(
        select(DurRule)
        .join(
            ProductDur,
            (DurRule.type_name == ProductDur.type_name)
            & (DurRule.dur_code == ProductDur.dur_code)
            & (DurRule.mix_type == ProductDur.mix_type)
            & (DurRule.mix_key == ProductDur.mix_key),
        )
        .where(ProductDur.item_seq == item_seq, ProductDur.type_name != "병용금기")
    ).scalars()

    findings, seen = [], set()
    for r in rows:
        if r.type_name not in DUR_TYPES:
            continue
        ftype, level = DUR_TYPES[r.type_name]
        detail = _dur_detail(r)
        key = (ftype, r.ingr_name, detail)  # 같은 내용이 여러 줄이면 하나만 (D-09)
        if key in seen:
            continue
        seen.add(key)
        findings.append(
            Finding(
                type=ftype,
                level=level,
                item_seqs=[item_seq],
                ingredient=r.ingr_name,
                grade=r.grade if ftype == "pregnancy" else None,
                source=f"DUR {r.type_name}",
                detail=detail,
            )
        )
    # 확정(임부 · 연령)을 위로
    findings.sort(key=lambda f: f.level != "confirmed")
    return findings


def _condition_keywords(condition: str) -> list[str]:
    # data/condition_keywords.yaml (🅱 파일) 이 있으면 그 단어, 없으면 지병 이름 그대로
    if CONDITION_KEYWORDS_PATH.exists():
        try:
            import yaml

            data = yaml.safe_load(CONDITION_KEYWORDS_PATH.read_text(encoding="utf-8")) or {}
            words = data.get(condition)
            if isinstance(words, list) and words:
                return [str(w) for w in words]
        except Exception:
            pass
    return [condition]


def _sentences(text: str) -> list[str]:
    # 마침표 · 줄바꿈 기준으로 문장 나누기 (5-4)
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def _highlights(profile: Profile, texts: dict[str, str], dur: list[Finding]) -> list[str]:
    lines = []
    if profile.pregnant:
        # 등급별로 한 줄, 1등급 먼저
        by_grade: dict[str, list[str]] = {}
        for f in dur:
            if f.type == "pregnancy" and f.ingredient not in by_grade.setdefault(f.grade or "", []):
                by_grade[f.grade or ""].append(f.ingredient)
        for grade in sorted(by_grade):
            grade_text = f"임부금기 {grade}" if grade else "임부금기"
            lines.append(f"임신 중: {grade_text} 성분({', '.join(by_grade[grade])})이 있어요")

    sentences = [s for sec in CONDITION_SECTIONS if sec in texts for s in _sentences(texts[sec])]
    for condition in profile.conditions:
        words = _condition_keywords(condition)
        quotes: list[str] = []
        for s in sentences:
            quote = _quote(s, words)
            if quote and quote not in quotes:  # 같은 인용은 하나만
                quotes.append(quote)
            if len(quotes) == MAX_SENTENCES_PER_CONDITION:
                break
        lines.extend(f'{condition}: "{q}"' for q in quotes)
    return lines


def _quote(sentence: str, words: list[str]) -> str | None:
    # 문장에서 가장 먼저 나온 지병 단어 하나의 앞뒤만 잘라 인용. 없으면 None
    hits = [(sentence.find(w), w) for w in words if w in sentence]
    if not hits:
        return None
    if len(sentence) <= SHORT_SENTENCE_CHARS:
        return sentence
    pos, word = min(hits)
    start = max(0, pos - HIGHLIGHT_CONTEXT_CHARS)
    end = min(len(sentence), pos + len(word) + HIGHLIGHT_CONTEXT_CHARS)
    return ("…" if start > 0 else "") + sentence[start:end] + ("…" if end < len(sentence) else "")


def detail(item_seq: str, db: Session, profile: Profile | None = None) -> DrugDetail | None:
    product = db.get(Product, item_seq)
    if product is None:
        return None

    ingredients = [
        Ingredient(mtral_code=i.mtral_code, mtral_nm=i.mtral_nm, qnt=_qnt_text(i.qnt), unit=i.unit)
        for i in db.execute(
            select(ProductIngredient)
            .where(ProductIngredient.item_seq == item_seq)
            .order_by(ProductIngredient.tamt_seq, ProductIngredient.mtral_sn)
        ).scalars()
    ]

    # e약은요가 있으면 easy 전부, 없으면 허가 원문(permit)에 있는 섹션만
    source = "easy" if product.has_easy else "permit"
    order = case({s: i for i, s in enumerate(SECTION_ORDER)}, value=DrugText.section)
    texts = {
        t.section: t.body
        for t in db.execute(
            select(DrugText.section, DrugText.body)
            .where(DrugText.item_seq == item_seq, DrugText.source == source)
            .order_by(order)
        )
    }

    dur = _dur_findings(item_seq, db)
    highlights = _highlights(profile, texts, dur) if profile else []

    return DrugDetail(
        item_seq=product.item_seq,
        item_name=product.item_name,
        entp_name=product.entp_name,
        otc_type=product.otc_type,
        has_easy=bool(product.has_easy),
        ingredients=ingredients,
        texts=texts,
        dur=dur,
        highlights=highlights,
        notice=None if product.has_easy else NO_EASY_NOTICE,
    )
