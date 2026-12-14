import { request } from './request.js'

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

export function logout(username) {
  return request(`/auth/logout?username=${encodeURIComponent(username)}`, { method: 'POST' })
}

// 내 정보 → { pregnant, conditions, birth_year }
export function getProfile(username) {
  return request(`/profile?username=${encodeURIComponent(username)}`)
}

export function saveProfile(username, profile) {
  return request(`/profile?username=${encodeURIComponent(username)}`, {
    method: 'PUT',
    body: JSON.stringify(profile),
  })
}

export function deleteProfile(username) {
  return request(`/profile?username=${encodeURIComponent(username)}`, { method: 'DELETE' })
}
