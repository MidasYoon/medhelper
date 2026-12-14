import { useEffect, useState } from 'react'
import { getProfile, logout as logoutApi, saveProfile as saveProfileApi } from '../api/auth.js'
import { EMPTY_PROFILE, UserContext } from './userContext.js'

// 새로고침해도 같은 탭에서는 로그인 아이디가 남도록 sessionStorage 에 보관
// 건강 정보는 서버 세션에만 두고 브라우저에는 저장하지 않음
const STORAGE_KEY = 'medhelper-user'

function loadUsername() {
  try {
    return sessionStorage.getItem(STORAGE_KEY) || 'guest'
  } catch {
    return 'guest'
  }
}

function UserProvider({ children }) {
  const [username, setUsername] = useState(loadUsername)
  const [profile, setProfile] = useState(EMPTY_PROFILE)

  useEffect(() => {
    try {
      sessionStorage.setItem(STORAGE_KEY, username)
    } catch {
      // 저장 실패해도 화면 동작에는 영향 없음
    }
    getProfile(username)
      .then(setProfile)
      .catch(() => setProfile(EMPTY_PROFILE))
  }, [username])

  const saveProfile = async (next) => {
    const saved = await saveProfileApi(username, next)
    setProfile(saved)
    return saved
  }

  // TODO: 로그인 API 완성 후 토큰 보관
  const loginAs = (loginId) => setUsername(loginId)

  const logout = async () => {
    await logoutApi(username).catch(() => null)
    setProfile(EMPTY_PROFILE)
    setUsername('guest')
  }

  const value = { username, profile, isGuest: username === 'guest', saveProfile, loginAs, logout }
  return <UserContext.Provider value={value}>{children}</UserContext.Provider>
}

export default UserProvider
