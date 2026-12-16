import { useEffect, useState } from 'react'
import { getProfile, logout as logoutApi, saveProfile as saveProfileApi } from '../api/auth.js'
import { AUTH_LOGOUT_EVENT, clearToken, getToken, saveToken } from '../api/request.js'
import { EMPTY_PROFILE, UserContext } from './userContext.js'

// 새로고침해도 같은 탭에서는 로그인 아이디 · 토큰이 남도록 sessionStorage 에 보관
// 건강 정보는 서버 세션에만 두고 브라우저에는 저장하지 않음
const STORAGE_KEY = 'medhelper-user'
const GUEST = 'guest'

function loadUsername() {
  // 토큰이 없으면 아이디가 남아 있어도 guest (서버가 토큰으로 사람을 구별함)
  if (!getToken()) return GUEST
  try {
    return sessionStorage.getItem(STORAGE_KEY) || GUEST
  } catch {
    return GUEST
  }
}

function UserProvider({ children }) {
  const [username, setUsername] = useState(loadUsername)
  const [profile, setProfile] = useState(EMPTY_PROFILE)
  const isGuest = username === GUEST

  useEffect(() => {
    try {
      if (isGuest) sessionStorage.removeItem(STORAGE_KEY)
      else sessionStorage.setItem(STORAGE_KEY, username)
    } catch {
      // 저장 실패해도 화면 동작에는 영향 없음
    }
    // guest 는 서버가 빈 내 정보를 돌려줌
    getProfile()
      .then(setProfile)
      .catch(() => setProfile(EMPTY_PROFILE))
  }, [username, isGuest])

  // 토큰이 만료 · 거절되면(request.js 가 알림) guest 로 돌아감. 서버 logout 은 부르지 않음
  useEffect(() => {
    const toGuest = () => {
      setProfile(EMPTY_PROFILE)
      setUsername(GUEST)
    }
    window.addEventListener(AUTH_LOGOUT_EVENT, toGuest)
    return () => window.removeEventListener(AUTH_LOGOUT_EVENT, toGuest)
  }, [])

  const saveProfile = async (next) => {
    // guest 는 서버가 401 을 주므로 부르지 않음
    if (isGuest) throw new Error('로그인하면 내 정보를 저장할 수 있어요')
    const saved = await saveProfileApi(next)
    setProfile(saved)
    return saved
  }

  const loginAs = (loginId, token) => {
    saveToken(token)  // 아이디보다 먼저 저장 → 이어지는 getProfile 에 토큰이 붙음
    setUsername(loginId)
  }

  const logout = async () => {
    await logoutApi().catch(() => null)
    clearToken()
    setProfile(EMPTY_PROFILE)
    setUsername(GUEST)
  }

  const value = { username, profile, isGuest, saveProfile, loginAs, logout }
  return <UserContext.Provider value={value}>{children}</UserContext.Provider>
}

export default UserProvider
