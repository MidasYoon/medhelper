from fastapi import APIRouter

from schemas.auth_schema import Profile
from services import profile_service

profile_router = APIRouter(tags=["Profile"])


@profile_router.get("")
def get_profile(username: str) -> Profile:
    return profile_service.get_profile(username)


@profile_router.put("")
def put_profile(username: str, profile: Profile) -> Profile:
    """내 정보 저장. save_consent 가 true 일 때만 DB 저장, 아니면 세션에만"""
    return profile_service.put_profile(username, profile)


@profile_router.delete("")
def delete_profile(username: str) -> dict:
    return profile_service.delete_profile(username)
