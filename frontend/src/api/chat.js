import { request } from './request.js'

// 질문 전송 → { answer, judgement, candidates, sources }
// 누구인지는 서버가 토큰(request.js 가 붙이는 Authorization 헤더)으로 확인함
export function sendChat(message) {
  return request('/chat', {
    method: 'POST',
    body: JSON.stringify({ message }),
  })
}
