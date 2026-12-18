import os
import re, yaml 
from sqlalchemy.orm import Session
from pathlib import Path
from database.drug_db import search_drugs, search_dur, search_ingredients, search_texts, search_dose_rules
from datetime import date
from dotenv import load_dotenv

load_dotenv()

_KEYWORDS_PATH = Path(__file__).resolve().parent.parent / "data" / "condition_keywords.yaml"
_MG = {"밀리그램": 1, "그램": 1000, "마이크로그램": 0.001}

def check_dur(item_seqs: list[str], pregnant: bool, birth_year: int | None, conditions: list[str], db: Session) -> dict:
    #결과 틀
    result = {
        "level": "unknown",
        "title": "",
        "drugs": [],
        "findings": [],
        "profile_applied": {"pregnant": pregnant, "conditions": conditions, "birth_year": birth_year},
        "notices": [],
        "supplement_warnings": [],
        "data_as_of": os.getenv("DATA_AS_OF"), #식약처 데이터를 내려받은시점
    }

    drugs = {p.item_seq: p for p in search_drugs(item_seqs, db)}

    for seq in item_seqs:
        p = drugs.get(seq)
        if p is None: 
            result["notices"].append(f"{seq} : DB에서 찾지 못한 약이에요.")
            continue
        result["drugs"].append({
            "item_seq": p.item_seq, 
            "item_name": p.item_name,
            "otc_type": p.otc_type, 
            "has_easy": bool(p.has_easy)
        }) 
        if p.otc_type == "전문의약품":
            result["notices"].append("처방의약품은 쉬운 설명과 지병 관련 주의 정보가 없어요. 복용 전에 의사·약사와 상담하세요.")
              
    durs = search_dur(item_seqs, db)
    text = search_texts(item_seqs, db)
    ingredients = search_ingredients(item_seqs, db)

    result["findings"] += _pregnancy(durs, pregnant) # 임부 금기
    result["findings"] += _age_and_elderly(durs, birth_year, result["notices"]) # 특정연령대 금기 & 노인주의
    result["findings"] += _duration(durs) # 투여기간주의
    result["findings"] += _combination(durs, item_seqs) # 병용금기
    result["findings"] += _efficacy_duplicate(durs, item_seqs) # 효능군중복
    result["findings"] += _duplicate_ingredient(ingredients, item_seqs) # 같은 성분 중복
    result["findings"] += _condition_text(text, drugs, conditions) # 지병 여부
    result["findings"] += _age_text(text, drugs, birth_year) # 주의사항 글의 나이 (DUR 연령금기에 없는 약)
    result["findings"] += _interaction_text(text, drugs, ingredients, item_seqs)

    result["level"], result["title"] = _level_and_title(result["findings"])

    return result

def _level_and_title(findings):
    if not findings:
        return "unknown", "공식 데이터에서 확인되지 않았어요 (안전하다는 뜻은 아니에요)"
    types = {f["type"] for f in findings}
    levels = {f["level"] for f in findings}
    level = "confirmed" if "confirmed" in levels else "caution"

    if types & {"combination", "duplicate_ingredient", "efficacy_duplicate"}:
        return level, "함께 복용하지 마세요"
    if "daily_max" in types:
        return level, "하루 최대량을 넘어요"
    if "age" in types or any(f["type"] == "pregnancy" and f.get("grade") == "1등급" for f in findings):
        return level, "복용하지 마세요"
    if "pregnancy" in types:
        return level, "의사 판단 없이 복용하지 마세요"
    return level, "복용 전 약사와 상담하세요"

# 임부 금기
def _pregnancy(dur_rows, pregnant: bool) -> list[dict]:
    if not pregnant:
        return [] # 임신 중이 아니면 빈 리스트
    
    findings = []
    contraindication = set() # 같은금기 사항은 한번만 나오게
    for rule, dur in dur_rows:
        if rule.type_name == "임부금기":
            key = (dur.item_seq, rule.ingr_name, rule.grade)
            if key in contraindication:
                continue
            contraindication.add(key)

            reason = rule.content if rule.content and rule.content != "-" else None
            if rule.grade == "1등급":
                detail = "임신 중 복용하지 마세요 (임부금기 1등급)."
                if reason:
                    detail += f" 사유: {reason}"
            else: #2등급
                detail = "임신 중에는 의사가 필요하다고 판단할 때만 복용해요. 의사·약사와 상담하세요 (임부금기 2등급)."
            
            findings.append({
                "type": "pregnancy",
                "level": "confirmed",
                "item_seqs": [dur.item_seq],
                "ingredient": rule.ingr_name,
                "grade": rule.grade,
                "source": "DUR 임부금기",
                "detail": detail,
            })
    return findings

# 특정연령대 금기 & 노인주의
def _age_and_elderly(dur_rows, birth_year, notices) -> list[dict]:
    if birth_year is None: #나이가 없으면 건너뜀
        notices.append("나이 정보가 없어 연령 금기는 확인하지 않았어요.")
        return []
    year = date.today().year
    ages = [year - birth_year, year-birth_year -1]

    findings = []
    contraindication = set() # 같은금기 사항은 한번만 나오게
    for rule, dur in dur_rows:
        if rule.type_name == "특정연령대금기":
            if not _matches_age(rule, birth_year) : 
                continue
            key = (dur.item_seq, rule.ingr_name, rule.age_base)
            if key in contraindication:
                continue
            contraindication.add(key)
            detail = f"{rule.age_base}는 복용하지 마세요 (DUR 특정연령대금기)."
            if rule.content and rule.content != "-":
                detail += f" 사유: {rule.content}"
            findings.append({
                "type": "age",
                "level": "confirmed",
                "item_seqs": [dur.item_seq],
                "ingredient": rule.ingr_name,
                "source": "DUR 특정연령대금기",
                "detail": detail
            })
        elif rule.type_name == "노인주의":
            if not any(a >= 65 for a in ages): #65세 이상
                continue
            key = (dur.item_seq, rule.ingr_name, "노인주의")
            if key in contraindication:
                continue
            contraindication.add(key)
            findings.append({
                "type": "elderly",
                "level": "caution",
                "item_seqs": [dur.item_seq],
                "ingredient": rule.ingr_name,
                "source": "DUR 노인주의",
                "detail": "65세 이상은 주의가 필요한 성분이에요 (DUR 노인주의).",
            })
    return findings

# 나이가 해당되는지
def _matches_age(rule, birth_year) -> bool:
    year = date.today().year
    ages = [year - birth_year, year-birth_year -1] # 만나이 포함

    if rule.age_unit in ("개월", "주"):
        return any(0 <= a <= 1 for a in ages)

    for a in ages:
        if rule.age_cmp == "이하" and a <= rule.age_limit: return True
        if rule.age_cmp == "미만" and a < rule.age_limit: return True
        if rule.age_cmp == "이상" and a >= rule.age_limit: return True
        if rule.age_cmp == "초과" and a > rule.age_limit: return True
    
    return False

# 투여기간주의
def _duration(dur_rows):  
    findings = []
    contraindication = set() # 같은금기 사항은 한번만 나오게
    for rule, dur in dur_rows:
        if rule.type_name == "투여기간주의":
            key = (dur.item_seq, rule.ingr_name, rule.max_days)
            if key in contraindication:
                continue
            contraindication.add(key)
            findings.append({
                "type": "duration",
                "level": "caution",
                "item_seqs": [dur.item_seq],
                "ingredient": rule.ingr_name,
                "source": "DUR 투여기간주의",
                "detail": f"{rule.max_days}일을 넘겨 복용하지 마세요. 장기 복용 시 의사·약사와 상담하세요 (DUR 투여기간주의)."
            })
    return findings  

# 병용금기
def _combination(dur_rows, item_seqs):
    if len(item_seqs) < 2 :
        return []

    # 
    codes = {}
    for rule, dur in dur_rows:
        if rule.type_name == "병용금기":
            codes.setdefault(dur.item_seq, set()).add(dur.dur_code)
        
    findings = []
    contraindication = set() 
    for rule, dur in dur_rows:
        if rule.type_name != "병용금기":
            continue
        a = dur.item_seq
        for b, b_codes in codes.items():
            if b == a:
                continue
            if rule.partner_dur_code not in b_codes:
                continue
            key = (frozenset([a,b]), frozenset([rule.dur_code, rule.partner_dur_code]))
            if key in contraindication:
                continue
            contraindication.add(key)
            detail = f"{rule.ingr_name}와 {rule.partner_ingr_name}는 함께 복용하면 안 돼요 (DUR 병용금기)."
            if rule.content and rule.content != "-":
                detail += f" 사유: {rule.content}" 
            findings.append({
                "type": "combination", 
                "level": "confirmed",
                "item_seqs": [a, b],
                "ingredient": f"{rule.ingr_name}+{rule.partner_ingr_name}",
                "source": "DUR 병용금기", 
                "detail": detail
            })
    return findings

# 효능군중복(DUR 규칙 (dur_rules.effect_name))
def _efficacy_duplicate(dur_rows, item_seqs):
    if len(item_seqs) < 2 : 
        return []
    groups = {}
    for rule, dur in dur_rows:
        if rule.type_name == "효능군중복" and rule.effect_name:
            groups.setdefault(rule.effect_name, {})[dur.item_seq] = rule.ingr_name

    findings = []
    for effect, drugs in groups.items():
        if len(drugs) < 2:
            continue
        findings.append({
            "type": "efficacy_duplicate",
            "level": "confirmed",
            "item_seqs": list(drugs.keys()),
            "ingredient": ", ".join(sorted(set(drugs.values()))),
            "source": "DUR 효능군중복",
            "detail": f"두 약 모두 {effect} 계열이에요 (DUR 효능군중복)."
        })
    return findings

#같은 성분 중복(허가 성분표 (product_ingredients.mtral_code))
def _duplicate_ingredient(ingredients, item_seqs):
    if len(item_seqs) < 2:
        return [] # 약이 1개면 중복 볼 필요 없음
    groups = {}
    for ing in ingredients:
        g = groups.setdefault(ing.mtral_code, {"name": ing.mtral_nm, "seqs": []})
        if ing.item_seq not in g["seqs"]:   # 한 약에 같은 성분이 두 줄이어도 한 번만
            g["seqs"].append(ing.item_seq)
    findings = []
    for code, g in groups.items():
        if len(g["seqs"]) < 2:
            continue
        findings.append({
            "type": "duplicate_ingredient",
            "level": "confirmed",
            "item_seqs": g["seqs"],
            "ingredient": g["name"],
            "source": "허가정보 성분",
            "detail": f"두 약 모두 {g['name']}이 들어 있어요. 같은 성분을 겹쳐 먹게 돼요."
        })
    return findings

def _condition_text(texts, dur_rows, conditions):
    if not conditions:
        return []
    with open(_KEYWORDS_PATH, encoding="utf-8") as f:
        keywords = yaml.safe_load(f)

    findings = []
    contraindication = set() 
    for t in texts:
        d = dur_rows.get(t.item_seq)
        if d is None or d.otc_type=="전문의약품":
            continue
        if d.has_easy and t.source != "easy":
            continue
        if not d.has_easy and not (t.source == "permit" and t.section == "atpn"):
            continue

        sentences = re.split(r"[.\n]", t.body)
        for cond in conditions:
            for word in keywords.get(cond, []):
                if (t.item_seq, word) in contraindication:
                    continue
                hit = next((s.strip() for s in sentences if word in s), None)
                if hit is None:
                    continue
                contraindication.add((t.item_seq, word))
                findings.append({
                    "type": "condition_text",
                    "level": "caution",
                    "item_seqs": [t.item_seq],
                    "source": "e약은요 주의사항" if t.source == "easy" else "허가정보 주의사항",
                    "detail": f"{d.item_name} 주의사항에 '{word}'가 나와요.",
                    "quote": hit,
                    "chunk_id": f"{t.item_seq}:{t.section}",
                })
    return findings

# 예: 만 3개월 미만, 만 2세 미만, 15세 이하
_AGE_TEXT = re.compile(r"(?:만\s*)?(\d+)\s*(세|개월)\s*(미만|이하)")

def _age_text(texts, dur_rows, birth_year):
    if birth_year is None:
        return []
    age = date.today().year - birth_year  # 1살 미만이면 0

    findings = []
    contraindication = set()
    for t in texts:
        d = dur_rows.get(t.item_seq)
        if d is None or d.otc_type == "전문의약품":
            continue
        # 지병과 같은 글에서 찾되, 용량표가 있는 사용법은 뺌
        if d.has_easy and not (t.source == "easy" and t.section in ("atpn_warn", "atpn")):
            continue
        if not d.has_easy and not (t.source == "permit" and t.section == "atpn"):
            continue

        for s in re.split(r"[.\n]", t.body):
            for m in _AGE_TEXT.finditer(s):
                n, unit, kind = int(m.group(1)), m.group(2), m.group(3)
                months = age * 12  # 개월 수는 모르므로 가장 어린 쪽으로 봄
                limit = n if unit == "개월" else n * 12
                hit = months < limit if kind == "미만" else months <= limit
                if not hit or (t.item_seq, m.group(0)) in contraindication:
                    continue
                contraindication.add((t.item_seq, m.group(0)))
                findings.append({
                    "type": "condition_text",
                    "level": "caution",
                    "item_seqs": [t.item_seq],
                    "source": "e약은요 주의사항" if t.source == "easy" else "허가정보 주의사항",
                    "detail": f"{d.item_name} 주의사항에 '{m.group(0)}'이 나와요.",
                    "quote": s.strip(),
                    "chunk_id": f"{t.item_seq}:{t.section}",
                })
    return findings

def check_daily_dose(doses, db: Session) -> dict:
    result = {"findings": [], "results": [], "notices": []}

    # 약별 하루 개수 
    per_day = {}
    for d in doses:
        seq = d.item_seq if hasattr(d, "item_seq") else d["item_seq"]
        n   = d.per_dose if hasattr(d, "per_dose") else d["per_dose"]
        t   = d.times_per_day if hasattr(d, "times_per_day") else d["times_per_day"]
        per_day[seq] = n * t
    item_seqs = list(per_day)

    products = {p.item_seq: p for p in search_drugs(item_seqs, db)}

    # 성분별 합계
    totals = {}
    for ing in search_ingredients(item_seqs, db):
        mg = _to_mg(ing.qnt, ing.unit)
        if mg is None:
            result["notices"].append(f"{ing.mtral_nm}: 함량 정보가 없어 계산하지 못했어요.")
            continue
        g = totals.setdefault(ing.mtral_code, {"name": ing.mtral_nm, "total_mg": 0.0, "seqs": []})
        g["total_mg"] += mg * per_day[ing.item_seq]
        if ing.item_seq not in g["seqs"]:
            g["seqs"].append(ing.item_seq)

    rules = {r.ingr_name: r for r in search_dose_rules([g["name"] for g in totals.values()], db)}
    for code, g in totals.items():
        rule = rules.get(g["name"])
        if rule is None:
            continue                      # 규칙 없음 → 4)로
        max_mg = _to_mg(rule.max_qty, rule.max_qty_unit)
        if not max_mg:                    # 0 또는 None → 판정 안 함
            result["notices"].append(f"{g['name']}: 최대량 정보가 없어 판정하지 못했어요.")
            continue
        exceeded = g["total_mg"] > max_mg
        result["results"].append({
            "ingredient": g["name"], "total_mg": round(g["total_mg"]), "max_mg": round(max_mg),
            "exceeded": exceeded, "basis": "DUR 용량주의",
        })
        if exceeded:
            result["findings"].append({
                "type": "daily_max", "level": "confirmed", "item_seqs": g["seqs"],
                "ingredient": g["name"], "source": "DUR 용량주의",
                "detail": f"{g['name']} 하루 합계 {round(g['total_mg'])}mg으로 최대 {round(max_mg)}mg을 넘어요.",
            })
    return result

def _to_mg(qty, unit):
    if qty is None or unit not in _MG:
        return None
    return float(qty) * _MG[unit]

# 성분명 끝에 붙는 염 이름 (떼고 한 번 더 찾음)
_SALTS = ("아르기닌", "염산염", "나트륨", "칼륨", "칼슘", "마그네슘", "말레산염", "시트르산염", "무수물", "수화물")
_COMMON_NAMES = {"아세틸살리실산": ["아스피린"], "아세트아미노펜": ["파라세타몰"]}
_SECTION_ORDER = {"intrc": 0, "atpn_warn": 1, "atpn": 2}

def _search_names(ingredients, item_seqs) -> dict[str, list[str]]:
    # 약마다 "다른 약 글에서 찾을 이름" 목록
    names = {seq: [] for seq in item_seqs}
    for ing in ingredients:
        if ing.item_seq not in names:
            continue
        found = [ing.mtral_nm]
        stripped = ing.mtral_nm
        for salt in _SALTS:
            if stripped.endswith(salt) and len(stripped) > len(salt):
                stripped = stripped[: -len(salt)]
                found.append(stripped)
                break
        for n in list(found):
            found += _COMMON_NAMES.get(n, [])
        for n in found:
            if len(n) >= 2 and n not in names[ing.item_seq]:
                names[ing.item_seq].append(n)
    return names

def _interaction_text(texts, drugs, ingredients, item_seqs):
    # 한 약의 설명 글에 다른 약의 성분 이름이 나오면 주의 (글에서 찾은 것 → caution)
    if len(item_seqs) < 2:
        return []
    names = _search_names(ingredients, item_seqs)

    findings = []
    done = set()   # (A, B) 한 번만
    for t in sorted(texts, key=lambda x: _SECTION_ORDER.get(x.section, 9)):
        a = drugs.get(t.item_seq)
        if a is None or a.otc_type == "전문의약품":
            continue
        if a.has_easy and t.source != "easy":
            continue
        if not a.has_easy and not (t.source == "permit" and t.section == "atpn"):
            continue

        sentences = [s.strip() for s in re.split(r"[.\n]", t.body) if s.strip()]
        for b_seq in item_seqs:
            if b_seq == t.item_seq or (t.item_seq, b_seq) in done:
                continue
            hit = None
            for word in names.get(b_seq, []):
                sentence = next((s for s in sentences if word in s), None)
                if sentence:
                    hit = (word, sentence)
                    break
            if hit is None:
                continue
            done.add((t.item_seq, b_seq))
            if t.source == "easy":
                source = "e약은요 상호작용" if t.section == "intrc" else "e약은요 주의사항"
            else:
                source = "허가정보 주의사항"
            findings.append({
                "type": "interaction_text",
                "level": "caution",
                "item_seqs": [t.item_seq, b_seq],
                "ingredient": hit[0],
                "source": source,
                "detail": f"{a.item_name} 설명에 {hit[0]}이 나와요.",
                "quote": hit[1],
                "chunk_id": f"{t.item_seq}:{t.section}",
            })
    return findings
