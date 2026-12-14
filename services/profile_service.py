from schemas.auth_schema import Profile

# 사용자별 내 정보 (세션에만 저장)
_store: dict[str, Profile] = {}


def get_profile(username: str) -> Profile:
    return _store.get(username, Profile())


def put_profile(username: str, profile: Profile) -> Profile:
    _store[username] = profile
    return profile


def delete_session_profile(username: str) -> None:
    _store.pop(username, None)


def delete_profile(username: str) -> dict:
    delete_session_profile(username)
    return {"message": "내 정보를 삭제했습니다"}
