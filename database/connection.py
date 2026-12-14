import os

from dotenv import load_dotenv
from sqlalchemy import create_engine  # MySQL 연결
from sqlalchemy.engine import URL  # 접속 URL 생성
from sqlalchemy.orm import (
    DeclarativeBase,  # 테이블 모델 부모 클래스
    sessionmaker,  # 세션 생성
)

load_dotenv()  # .env 의 DB 설정 로드

# mysql+pymysql://아이디:비밀번호@주소:포트/medhelper?charset=utf8mb4
DATABASE_URL = URL.create(
    "mysql+pymysql",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "3306")),
    database=os.getenv("DB_NAME", "medhelper"),
    query={"charset": "utf8mb4"},  # 한글 깨짐 방지 (DB README 3번)
)

# echo=True : 실행 SQL 로그 출력
engine = create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)


# 테이블 모델은 Base 를 상속
class Base(DeclarativeBase):
    pass


# 세션 팩토리
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()  # 세션 열기
    try:
        yield db  # 라우터에 전달
    finally:
        db.close()  # 세션 닫기
