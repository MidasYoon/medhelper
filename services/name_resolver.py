import re
import csv
from pathlib import Path
from sqlalchemy.orm import Session
from rapidfuzz import fuzz, process
from database.drug_db import search, all_drugs
from models.drug_model import Product
from sqlalchemy import select

_NAMES: dict[str, str] = {} # 정규화 이름
_ORIG: dict[str, str] = {} # DB 상의 원래 이름

_ALIASES: dict[str, str] = {} # 별칭명, item_seq
_CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "aliases.csv"

def resolve_drug(name: str, db: Session) -> dict:
    name_norm = normalize(name) #정규화
    if not name_norm:   # 빈 입력·공백·괄호만 있는 입력은 찾을 수 없음 ("" 는 모든 이름의 앞부분과 일치해 버린다)
        return {"status": "fail", "candidates": []}
    print(name_norm)
    names = _load_names(db)
    aliases  = load_aliases()

    # 0단계: 정규화 전 원래 이름(앞뒤 공백만 제거)이 item_name과 정확히 같은 품목 (S-09)
    raw = name.strip()
    same = [s for s in names if _ORIG[s] == raw]
    if len(same) == 1:
        return {"status": "exact", "item_seq": same[0], "item_name": _ORIG[same[0]], "candidates": []}
    if len(same) >= 2:   # 이름이 완전히 같은 품목이 여러 개(3쌍)
        return {"status": "candidates", "candidates": [
            {"item_seq": s, "item_name": _ORIG[s], "score": 100.0} for s in same[:3]]}

    if name_norm in aliases :
        item_seq = aliases[name_norm]
        print(item_seq)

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
    elif len(starts) >= 2 : #db이름이 정규화 이름으로 시작하는게 2개 이상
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
        elif matches[0][1]>= 90 and (len(matches) == 1 or matches[1][1] < 90):
            item_seq = matches[0][2]
            result = {"status" : "exact", "item_seq": item_seq, "item_name": _ORIG[item_seq], "candidates": []}
        else:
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
