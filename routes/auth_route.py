from fastapi import APIRouter

from schemas.auth_schema import LoginRequest, LoginResponse, SignupRequest
from services import auth_service

auth_router = APIRouter(tags=["Auth"])


@auth_router.post("/signup")
def signup(req: SignupRequest) -> dict:
    return auth_service.signup(req)


@auth_router.post("/login")
def login(req: LoginRequest) -> LoginResponse:
    return auth_service.login(req)


@auth_router.post("/logout")
def logout(username: str) -> dict:
    """로그아웃 시 세션의 건강 정보 삭제"""
    return auth_service.logout(username)
