import { createContext, useContext } from 'react'

// 로그인 아이디와 내 정보를 모든 화면에서 같이 씀
export const UserContext = createContext(null)

export function useUser() {
  const ctx = useContext(UserContext)
  if (!ctx) throw new Error('useUser 는 UserProvider 안에서만 사용할 수 있습니다')
  return ctx
}

export const CONDITIONS = [
  '고혈압',
  '당뇨',
  '간질환',
  '신장질환',
  '위장질환',
  '천식',
  '심장질환',
  '갑상선질환',
]

export const EMPTY_PROFILE = { pregnant: false, conditions: [], birth_year: null }
