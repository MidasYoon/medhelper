from schemas.auth_schema import Profile

# 사용자별 건강 정보 (기본은 세션에만 저장 → 서버 메모리)
_store: dict[str, Profile] = {}


def get_profile(username: str) -> Profile:
    # TODO(C): 세션에 없으면 users 테이블(동의한 사용자)에서 불러오기
    return _store.get(username, Profile())


def put_profile(username: str, profile: Profile) -> Profile:
    _store[username] = profile
    # TODO(C): profile.save_consent 가 true 면 users 테이블에도 저장
    return profile


def delete_session_profile(username: str) -> None:
    _store.pop(username, None)


def delete_profile(username: str) -> dict:
    delete_session_profile(username)
    # TODO(C): users 테이블의 is_pregnant, birth_year, conditions 도 비우기
    return {"message": "내 정보를 삭제했습니다"}
