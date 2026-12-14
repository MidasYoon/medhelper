import { request } from './request.js'

// 약 이름 검색 → { status: exact | candidates | fail, item_seq, item_name, candidates }
export function searchDrugs(q) {
  return request(`/drugs/search?q=${encodeURIComponent(q)}`)
}

// 약 상세 → DrugDetail
export function getDrug(itemSeq) {
  return request(`/drugs/${itemSeq}`)
}
