from datetime import datetime

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, Enum, ForeignKey, Integer, SmallInteger, String
from sqlalchemy.orm import (
    Mapped,  # 타입 지정
    mapped_column,  # 컬럼 정의
)

from database.connection import Base  # 모델 Base


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    login_id: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    # 건강 정보는 세션에만 두므로 아래 3개는 사용하지 않음
    is_pregnant: Mapped[bool] = mapped_column(Boolean, default=False)
    birth_year: Mapped[int | None] = mapped_column(SmallInteger)
    conditions: Mapped[list | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


# 검색 로그 (건강 정보는 저장하지 않음)
class SearchLog(Base):
    __tablename__ = "search_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.user_id"))
    query: Mapped[str] = mapped_column(String(500))  # 입력한 이름
    correction: Mapped[str | None] = mapped_column(String(500))  # 고른 약 이름
    item_seqs: Mapped[list | None] = mapped_column(JSON)  # 매칭된 품목
    verdict: Mapped[str | None] = mapped_column(Enum("확정", "주의", "정보 없음"))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
