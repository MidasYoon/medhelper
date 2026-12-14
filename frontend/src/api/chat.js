import { request } from './request.js'

// 질문 전송 → { answer, judgement, candidates, sources }
export function sendChat(message, username) {
  return request('/chat', {
    method: 'POST',
    body: JSON.stringify({ message, username }),
  })
}
