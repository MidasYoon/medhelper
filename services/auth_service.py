from fastapi import HTTPException

from schemas.auth_schema import LoginRequest, LoginResponse, SignupRequest
from services.profile_service import delete_session_profile


def signup(req: SignupRequest) -> dict:
    # TODO(C): users 테이블에 login_id, password_hash 저장
    raise HTTPException(501, "회원가입은 아직 구현되지 않았습니다")


def login(req: LoginRequest) -> LoginResponse:
    # TODO(C): users 테이블에서 비밀번호 확인 후 세션 토큰 발급
    raise HTTPException(501, "로그인은 아직 구현되지 않았습니다")


def logout(username: str) -> dict:
    delete_session_profile(username)  # 로그아웃 시 세션의 건강 정보 삭제
    return {"message": "로그아웃 되었습니다"}
