// 개발: VITE_API_BASE 없음 → 상대 경로 (vite proxy 가 백엔드로 전달)
// 배포: .env.production 의 VITE_API_BASE(백엔드 주소) 로 직접 호출
const BASE = import.meta.env.VITE_API_BASE ?? ''

// 로그인 토큰은 sessionStorage 에 보관 (새로고침해도 유지, 탭을 닫으면 사라짐)
const TOKEN_KEY = 'medhelper-token'

// 토큰이 거절되면(401) 이 이벤트로 알림 → UserProvider 가 guest 로 돌아감
export const AUTH_LOGOUT_EVENT = 'auth:logout'

export function getToken() {
  try {
    return sessionStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function saveToken(token) {
  try {
    sessionStorage.setItem(TOKEN_KEY, token)
  } catch {
    // 저장 실패해도 이번 화면에서는 동작함 (새로고침하면 guest)
  }
}

export function clearToken() {
  try {
    sessionStorage.removeItem(TOKEN_KEY)
  } catch {
    // 무시
  }
}

export async function request(path, options = {}) {
  const token = getToken()
  const res = await fetch(BASE + path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  })
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    // 토큰을 보냈는데 401 → 만료 · 잘못된 토큰. 로그인 실패(토큰 없이 401)와 구별함
    if (res.status === 401 && token) {
      clearToken()
      window.dispatchEvent(new Event(AUTH_LOGOUT_EVENT))
    }
    // FastAPI 에러는 { detail: ... } 형태
    const detail = data?.detail
    const message = typeof detail === 'string' ? detail : `요청 실패 (${res.status})`
    const error = new Error(message)
    error.status = res.status
    throw error
  }
  return data
}
