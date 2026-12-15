from sqlalchemy.orm import Session
from models.drug_model import Product, ProductIngredient
from schemas.drug_schema import DrugDetail, DrugSearchResponse
from sqlalchemy import func, select

def search(name:str, db: Session) -> list[Product]:
    return db.scalars(select(Product).where(Product.name_normalized == name)).all()

def all_drugs(db:Session) -> list[Product]:
    return db.execute(select(Product.item_seq, Product.item_name)).all()