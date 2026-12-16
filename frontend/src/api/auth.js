import { request } from './request.js'

// 로그인 뒤 요청은 request.js 가 Authorization 헤더(토큰)를 붙임. username 은 보내지 않음

export function signup(loginId, password) {
  return request('/auth/signup', {
    method: 'POST',
    body: JSON.stringify({ login_id: loginId, password }),
  })
}

// → { login_id, token }
export function login(loginId, password) {
  return request('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ login_id: loginId, password }),
  })
}

export function logout() {
  return request('/auth/logout', { method: 'POST' })
}

// 내 정보 → { pregnant, conditions, birth_year } (토큰이 없으면 빈 값)
export function getProfile() {
  return request('/profile')
}

// 토큰이 없으면 401
export function saveProfile(profile) {
  return request('/profile', {
    method: 'PUT',
    body: JSON.stringify(profile),
  })
}

export function deleteProfile() {
  return request('/profile', { method: 'DELETE' })
}
