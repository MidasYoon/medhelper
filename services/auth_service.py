import os
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database.connection import SessionLocal
from models.user_model import User
from schemas.auth_schema import LoginRequest, LoginResponse, SignupRequest
from services.chat_service import reset_chat
from services.profile_service import delete_session_profile

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60  # 토큰 유효 시간 (상담 한 번 + 여유)

LOGIN_FAIL_MESSAGE = "아이디 또는 비밀번호가 맞지 않아요"  # 어느 쪽이 틀렸는지 알려 주지 않음
GUEST_ID = "guest"  # 토큰이 없을 때의 이름 (03_spec 7장)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")  # D-14
# auto_error=False: 헤더가 없어도 guest 로 처리하려고. Swagger 의 Authorize 버튼도 생김
bearer_scheme = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:
    # 401 응답 하나로 맞춤 (토큰 오류 · guest 가 내 정보를 바꾸려 할 때)
    return HTTPException(401, "로그인이 필요해요", headers={"WWW-Authenticate": "Bearer"})


def _secret_key() -> str:
    key = os.getenv("JWT_SECRET_KEY")
    if not key:
        raise HTTPException(500, "JWT_SECRET_KEY 가 설정되지 않았습니다")
    return key


def signup(req: SignupRequest) -> dict:
    # guest 는 비로그인 이름이라 겹치면 남의 대화 · 내 정보가 섞임 (대소문자 구별 없이)
    if req.login_id.strip().lower() == GUEST_ID:
        raise HTTPException(400, "사용할 수 없는 아이디예요")
    with SessionLocal() as db:
        if db.scalar(select(User.user_id).where(User.login_id == req.login_id)) is not None:
            raise HTTPException(409, "이미 있는 아이디예요")
        # 건강 정보 칸은 쓰지 않음 (D-17: 세션에만)
        db.add(User(login_id=req.login_id, password_hash=pwd_context.hash(req.password)))
        try:
            db.commit()
        except IntegrityError:  # 동시에 같은 아이디로 가입한 경우
            db.rollback()
            raise HTTPException(409, "이미 있는 아이디예요")
    return {"message": "회원가입 되었습니다"}


def login(req: LoginRequest) -> LoginResponse:
    with SessionLocal() as db:
        user = db.execute(
            select(User.login_id, User.password_hash).where(User.login_id == req.login_id)
        ).first()
    if user is None or not pwd_context.verify(req.password, user.password_hash):
        raise HTTPException(401, LOGIN_FAIL_MESSAGE)

    # DB 비교가 대소문자를 가리지 않아서, 입력값 말고 저장된 아이디를 씀
    return LoginResponse(login_id=user.login_id, token=create_token(user.login_id))


def create_token(login_id: str) -> str:
    # 토큰에는 아이디와 만료 시각만 (비밀번호 · 건강 정보 넣지 않음)
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": login_id, "exp": expire}, _secret_key(), algorithm=ALGORITHM)


def read_token(token: str) -> str:
    # 잘못됐거나 만료된 토큰은 401. 맞으면 login_id
    try:
        payload = jwt.decode(token, _secret_key(), algorithms=[ALGORITHM])
    except JWTError:
        raise unauthorized()
    login_id = payload.get("sub")
    if not login_id:
        raise unauthorized()
    return login_id


def get_login_id(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    """FastAPI 의존성. 쓰는 법: login_id: str = Depends(get_login_id)
    Authorization 헤더가 없으면 "guest", Bearer 토큰이면 그 login_id, 그 밖에는 401."""
    if "authorization" not in request.headers:
        return GUEST_ID
    # 헤더는 있는데 Bearer 모양이 아니면 HTTPBearer(auto_error=False)가 None 을 줌 → 401
    if credentials is None:
        raise unauthorized()
    return read_token(credentials.credentials)


def logout(login_id: str) -> dict:
    if login_id != GUEST_ID:  # guest 는 저장된 내 정보가 없음
        delete_session_profile(login_id)  # 로그아웃 시 세션의 건강 정보 삭제
        reset_chat(login_id)  # 다시 로그인했을 때 앞 대화가 이어지지 않게
    return {"message": "로그아웃 되었습니다"}
