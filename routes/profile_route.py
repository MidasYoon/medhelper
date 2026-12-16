from fastapi import APIRouter, Depends

from schemas.auth_schema import Profile
from services import profile_service
from services.auth_service import GUEST_ID, get_login_id, unauthorized

profile_router = APIRouter(tags=["Profile"])


@profile_router.get("")
def get_profile(login_id: str = Depends(get_login_id)) -> Profile:
    if login_id == GUEST_ID:  # 비로그인은 내 정보 없음
        return Profile()
    return profile_service.get_profile(login_id)


@profile_router.put("")
def put_profile(profile: Profile, login_id: str = Depends(get_login_id)) -> Profile:
    """내 정보 저장 (세션에만 저장). 로그인해야 함"""
    if login_id == GUEST_ID:  # guest 끼리 건강 정보가 섞이지 않게
        raise unauthorized()
    return profile_service.put_profile(login_id, profile)


@profile_router.delete("")
def delete_profile(login_id: str = Depends(get_login_id)) -> dict:
    if login_id == GUEST_ID:
        raise unauthorized()
    return profile_service.delete_profile(login_id)
