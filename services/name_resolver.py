import re
import csv
from pathlib import Path
from sqlalchemy.orm import Session
from rapidfuzz import fuzz, process
from database.drug_db import search, all_drugs
from models.drug_model import Product
from sqlalchemy import select

_NAMES: dict[str, str] = {} # 정규화한 이름
_ORIG: dict[str, str] = {} # DB 상의 원래 이름

_ALIASES: dict[str, str] = {} # 별칭명, item_seq
_CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "aliases.csv"

# 이름 끝에 붙어 오는 조사 (긴 것부터 뗌). 예: 타이래놀이랑 → 타이래놀
_PARTICLES = ("이랑", "하고", "이나", "이요", "에요", "랑", "이", "가", "은", "는", "을", "를", "와", "과", "도", "요")

def resolve_drug(name: str, db: Session) -> dict:
    result = _resolve(name, db)
    if result["status"] == "exact":
        return result
    # 못 찾았거나 후보만 나오면 끝의 조사를 떼고 다시 찾음 (판콜에이처럼 이름이 조사로 끝나는 약은 위에서 exact)
    # 판콜에이랑 → 판콜에(이랑) / 판콜에이(랑) 처럼 떼는 방법이 여럿이라 exact 가 나오는 쪽을 씀
    retries = [_resolve(s, db) for s in strip_particles(name) if len(normalize(s)) >= 2]
    for retry in retries:
        if retry["status"] == "exact":
            return retry
    if result["status"] == "fail":
        for retry in retries:
            if retry["status"] != "fail":
                return retry
    return result

def strip_particles(name: str) -> list[str]:
    # 끝의 조사를 뗀 이름들 (긴 조사부터)
    name = name.strip()
    return [name[: -len(p)] for p in _PARTICLES if name.endswith(p)]

def _resolve(name: str, db: Session) -> dict:
    name_norm = normalize(name) #정규화
    if not name_norm:   # 빈 입력·공백·괄호만 있는 입력은 찾을 수 없음
        return {"status": "fail", "candidates": []}
    names = _load_names(db)
    aliases  = load_aliases()

    # 0단계: 정규화 전 원래 이름이 item_name과 정확히 같은 품목 
    raw = name.strip()
    same = [s for s in names if _ORIG[s] == raw]
    if len(same) == 1:
        return {"status": "exact", "item_seq": same[0], "item_name": _ORIG[same[0]], "candidates": []}
    if len(same) >= 2:   # 이름이 완전히 같은 품목이 여러 개
        return {"status": "candidates", "candidates": [
            {"item_seq": s, "item_name": _ORIG[s], "score": 100.0} for s in same[:3]]}

    if name_norm in aliases and aliases[name_norm] in _ORIG:   # 별칭 번호가 DB에 없으면 건너뜀
        item_seq = aliases[name_norm]
        return {"status": "exact", "item_seq": item_seq, "item_name":_ORIG[item_seq], "candidates": []}

    exact = [s for s, n in names.items() if n == name_norm]
    starts = [s for s, n in names.items() if n.startswith(name_norm)]
    #drugs = search(name_norm, db)
    
    if len(exact) == 1: #정규화 이름과 DB 이름이 같은게 1개 
        item_seq = exact[0] 
        result = {
            "status": "exact",
            "item_seq": exact[0],
            "item_name": _ORIG[item_seq],
            "candidates": [],
        }
    elif len(starts) >= 1 : #db이름이 정규화 이름으로 시작하는게 1개 이상 (1개여도 candidates)
        result = {
            "status": "candidates",
            "candidates": [
                {"item_seq": s, "item_name": _ORIG[s], "score":100.0}
                for s in starts[:3] # 문서 기준 최대3개, 테스트 필요
            ]
        }
    else: # 몾찾으면 rapidfuzz
        matches = process.extract(
            name_norm, names, scorer=fuzz.partial_ratio, limit=3, score_cutoff=70
        )

        if not matches:
            result = {"status": "fail", "candidates": []}
        else:   # 점수가 높아도, 1개여도 항상 candidates 
            result = {"status": "candidates", "candidates": [
                {"item_seq": m[2], "item_name": _ORIG[m[2]], "score":m[1]}
                for m in matches ]}

    return result

def normalize(name:str) -> str:
    name = re.sub(r"\([^)]*\)", "", name)
    name = re.sub(r"\s+", "", name) # 공백제거
    name = name.lower()
    name = re.sub(r"mg|밀리그람", "밀리그램", name)
    return name

def load_aliases() -> dict[str, str]:
    if not _ALIASES:
        with open(_CSV_PATH, encoding="utf-8", newline="") as f :
            for row in csv.DictReader(f):
                _ALIASES[normalize(row["alias"])] = row["item_seq"]
    return _ALIASES

def _load_names(db: Session) -> dict[str, str]:
    if not _NAMES:
        for item_seq, item_name in load_all_names(db):
            _ORIG[item_seq] = item_name
            if "수출" not in item_name:
                _NAMES[item_seq] = normalize(item_name)
    return _NAMES

def load_all_names(db: Session):
    return all_drugs(db)
