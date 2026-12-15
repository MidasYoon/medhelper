from sqlalchemy.orm import Session
from rapidfuzz import fuzz, process
from database.drug_db import search, all_drugs, search_drugs
from models.drug_model import Product, ProductDur
from sqlalchemy import select

def check_dur(item_seqs: list[str], pregnant: bool, birth_year: int, conditions: list[str], db: Session) -> dict:
    drugs = search_drugs(item_seqs, db)


    #if pregnant:

    return ""
