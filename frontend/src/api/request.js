// 개발: VITE_API_BASE 없음 → 상대 경로 (vite proxy 가 백엔드로 전달)
// 배포: .env.production 의 VITE_API_BASE(백엔드 주소) 로 직접 호출
const BASE = import.meta.env.VITE_API_BASE ?? ''

export async function request(path, options = {}) {
  const res = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    // FastAPI 에러는 { detail: ... } 형태
    const detail = data?.detail
    const message = typeof detail === 'string' ? detail : `요청 실패 (${res.status})`
    const error = new Error(message)
    error.status = res.status
    throw error
  }
  return data
}
