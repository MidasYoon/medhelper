from sqlalchemy.orm import Session
from models.drug_model import Product, ProductIngredient, ProductDur, DurRule, DrugText
from schemas.drug_schema import DrugDetail, DrugSearchResponse
from sqlalchemy import func, select, or_

def search(name:str, db: Session) -> list[Product]:
    return db.scalars(select(Product).where(Product.name_normalized == name)).all()

def all_drugs(db:Session) -> list[Product]:
    return db.execute(select(Product.item_seq, Product.item_name)).all()

def search_drugs(item_seqs: list[str], db: Session):
    return db.scalars(select(Product).where(Product.item_seq.in_(item_seqs))).all()

def search_dur(item_seqs: list[str], db: Session) :
    return db.execute(
        select(DurRule, ProductDur)
        .join(DurRule, 
            (ProductDur.type_name == DurRule.type_name) 
            & (ProductDur.dur_code == DurRule.dur_code)
            & or_(
                ProductDur.type_name.in_(["병용금기", "노인주의"]),
                (ProductDur.mix_type == DurRule.mix_type)  # 중복되는 데이터가 많아 조건 더 붙임
                & (ProductDur.mix_key == DurRule.mix_key)
            ))
        .where(ProductDur.item_seq.in_(item_seqs))
    ).all()

def search_ingredients(item_seqs: list[str], db: Session):
    return db.scalars(select(ProductIngredient).where(ProductIngredient.item_seq.in_(item_seqs))).all()

def search_texts(item_seqs: list[str], db: Session):
    return db.scalars(
        select(DrugText).where(
            DrugText.item_seq.in_(item_seqs),
            DrugText.section.in_(["atpn_warn", "atpn", "intrc"]),
        )
    ).all()

def get_drug_texts(item_seq: str, section: str, db: Session):
    return db.scalar(
            select(DrugText.body)
                .where(
                    DrugText.item_seq == item_seq,
                    DrugText.source == "permit",
                    DrugText.section == section,
                )
            )

def search_dose_rules(ingr_names: list[str], db: Session):
    return db.scalars(
        select(DurRule).where(
            DurRule.type_name == "용량주의",
            DurRule.mix_type == "단일",
            DurRule.max_qty.is_not(None),
            DurRule.ingr_name.in_(ingr_names),
        )
    ).all()