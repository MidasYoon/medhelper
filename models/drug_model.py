from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import (
    Mapped,  # 타입 지정
    mapped_column,  # 컬럼 정의
)

from database.connection import Base  # 모델 Base

# 테이블은 DB 에 이미 있으므로 조회용으로만 사용


# 제품 기본정보
class Product(Base):
    __tablename__ = "products"

    item_seq: Mapped[str] = mapped_column(String(20), primary_key=True)  # 품목기준코드
    item_name: Mapped[str] = mapped_column(String(500))
    # 검색용: (수출명…) 제거, 공백 제거, 소문자
    name_normalized: Mapped[str] = mapped_column(String(500))
    item_eng_name: Mapped[str | None] = mapped_column(String(300))
    entp_name: Mapped[str | None] = mapped_column(String(100))  # 업체명
    otc_type: Mapped[str] = mapped_column(String(10))  # 전문의약품 / 일반의약품
    item_ingr_name: Mapped[str | None] = mapped_column(Text)  # 성분명 나열
    atc_code: Mapped[str | None] = mapped_column(String(100))
    edi_code: Mapped[str | None] = mapped_column(String(500))
    chart: Mapped[str | None] = mapped_column(Text)  # 성상
    storage_method: Mapped[str | None] = mapped_column(String(500))
    form_name: Mapped[str | None] = mapped_column(String(100))  # 제형
    form_code: Mapped[str | None] = mapped_column(String(10))  # day_max_dose.form_code 와 같은 체계
    form_source: Mapped[str | None] = mapped_column(Enum("dur", "chart", "name"))
    image_url: Mapped[str | None] = mapped_column(String(300))
    permit_date: Mapped[date | None] = mapped_column(Date)
    er_split_note: Mapped[str | None] = mapped_column(String(500))  # 서방정분할주의
    has_easy: Mapped[bool] = mapped_column(Boolean, default=False)  # e약은요 설명 있음
    content_hash: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(DateTime)


# 제품별 주성분·함량
class ProductIngredient(Base):
    __tablename__ = "product_ingredients"

    item_seq: Mapped[str] = mapped_column(
        String(20), ForeignKey("products.item_seq"), primary_key=True
    )
    tamt_seq: Mapped[int] = mapped_column(SmallInteger, primary_key=True)  # 총량 순번
    mtral_sn: Mapped[int] = mapped_column(SmallInteger, primary_key=True)  # 성분 순번
    mtral_code: Mapped[str] = mapped_column(String(7))  # 성분코드 M코드
    mtral_nm: Mapped[str] = mapped_column(String(300))
    qnt: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))  # 함량 (빈 값 많음)
    unit: Mapped[str | None] = mapped_column(String(20))


# 제품에 걸린 DUR
class ProductDur(Base):
    __tablename__ = "product_dur"

    item_seq: Mapped[str] = mapped_column(
        String(20), ForeignKey("products.item_seq"), primary_key=True
    )
    # 병용금기, 임부금기, 특정연령대금기, 용량주의, 투여기간주의, 노인주의, 효능군중복
    type_name: Mapped[str] = mapped_column(String(20), primary_key=True)
    dur_code: Mapped[str] = mapped_column(String(7), primary_key=True)  # 성분 DUR 코드 (D코드)
    mix_type: Mapped[str] = mapped_column(String(10), primary_key=True, default="")  # 단일/복합
    # 복합 상대 성분 D코드 정렬. 병용금기는 비움
    mix_key: Mapped[str] = mapped_column(String(200), primary_key=True, default="")


# 성분 DUR 규칙
class DurRule(Base):
    __tablename__ = "dur_rules"

    rule_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    type_name: Mapped[str] = mapped_column(String(20))
    dur_code: Mapped[str] = mapped_column(String(7))  # D코드
    mix_type: Mapped[str] = mapped_column(String(10), default="")
    mix_key: Mapped[str] = mapped_column(String(200), default="")
    ingr_name: Mapped[str] = mapped_column(String(100))
    mix_ingr: Mapped[str | None] = mapped_column(String(500))  # 복합 상대 성분 원문
    partner_dur_code: Mapped[str | None] = mapped_column(String(7))  # 병용금기 상대 D코드
    partner_mix_type: Mapped[str | None] = mapped_column(String(10))
    partner_ingr_name: Mapped[str | None] = mapped_column(String(100))
    form_name: Mapped[str | None] = mapped_column(String(600))  # 해당 제형
    grade: Mapped[str | None] = mapped_column(String(10))  # 임부금기 등급
    age_base: Mapped[str | None] = mapped_column(String(30))  # 원문 예: 18세 이하
    age_limit: Mapped[int | None] = mapped_column(SmallInteger)
    age_unit: Mapped[str | None] = mapped_column(Enum("세", "개월", "주", "일"))
    age_cmp: Mapped[str | None] = mapped_column(Enum("이하", "미만", "이상", "초과"))
    max_qty_raw: Mapped[str | None] = mapped_column(String(100))  # 원문 예: 4,000밀리그램
    max_qty: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))  # 단일 성분일 때만 숫자
    max_qty_unit: Mapped[str | None] = mapped_column(String(20))
    max_days: Mapped[int | None] = mapped_column(SmallInteger)  # 투여기간주의 최대 일수
    effect_name: Mapped[str | None] = mapped_column(String(50))  # 효능군중복 효능군
    content: Mapped[str | None] = mapped_column(Text)  # 금기·주의 사유
    remark: Mapped[str | None] = mapped_column(String(300))
    notification_date: Mapped[date | None] = mapped_column(Date)


# 1일 최대투여량
class DayMaxDose(Base):
    __tablename__ = "day_max_dose"

    mtral_code: Mapped[str] = mapped_column(String(7), primary_key=True)
    form_code: Mapped[str] = mapped_column(String(10), primary_key=True)
    route: Mapped[str] = mapped_column(String(20), primary_key=True, default="")  # 경구, 외용 …
    ingr_name: Mapped[str | None] = mapped_column(String(300))
    form_name: Mapped[str | None] = mapped_column(String(50))
    max_qty: Mapped[Decimal | None] = mapped_column(Numeric(16, 5))
    unit: Mapped[str | None] = mapped_column(String(20))


# 설명 텍스트 (easy: e약은요, permit: 허가 원문)
class DrugText(Base):
    __tablename__ = "drug_texts"

    item_seq: Mapped[str] = mapped_column(
        String(20), ForeignKey("products.item_seq"), primary_key=True
    )
    source: Mapped[str] = mapped_column(Enum("easy", "permit"), primary_key=True)
    # 효능, 사용법, 경고, 주의사항, 상호작용, 부작용, 보관법
    section: Mapped[str] = mapped_column(
        Enum("efcy", "use_method", "atpn_warn", "atpn", "intrc", "se", "deposit"),
        primary_key=True,
    )
    body: Mapped[str] = mapped_column(MEDIUMTEXT)
    content_hash: Mapped[str] = mapped_column(String(64))
    source_updated: Mapped[date | None] = mapped_column(Date)
    embedded_at: Mapped[datetime | None] = mapped_column(DateTime)  # NULL 이면 임베딩 대기
