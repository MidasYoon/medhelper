from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import text

from database.connection import engine
from rag import retriever
from routes.auth_route import auth_router
from routes.chat_route import chat_router
from routes.drug_route import drug_router
from routes.profile_route import profile_router

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("=== 서버 시작 : medhelper DB 연결 확인 ===")
    # 테이블은 이미 만들어져 있으므로 create_all 하지 않음
    with engine.connect() as conn:
        count = conn.execute(text("SELECT COUNT(*) FROM products")).scalar()
        print("products 행 수 : ", count)
    # 첫 검색이 느리지 않게 FAISS·BM25 미리 준비 (서버 시작이 18초쯤 늦어짐)
    print("=== 검색 준비 중 ===")
    retriever.warmup()
    print("=== 검색 준비 끝 ===")
    yield
    print("=== 서버 종료 ===")


app = FastAPI(title="복약 도우미 API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router, prefix="/chat")
app.include_router(drug_router, prefix="/drugs")
app.include_router(auth_router, prefix="/auth")
app.include_router(profile_router, prefix="/profile")

_INDEX = Path(__file__).parent / "static" / "index.html"


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(_INDEX)


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
