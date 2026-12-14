import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getDrug, searchDrugs } from '../api/drugs.js'
import styles from './SearchPage.module.css'

const SECTION_LABEL = {
  efcy: '효능',
  use_method: '사용법',
  atpn_warn: '경고',
  atpn: '주의사항',
  intrc: '상호작용',
  se: '부작용',
  deposit: '보관법',
}

function SearchPage() {
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const [candidates, setCandidates] = useState([])
  const [detail, setDetail] = useState(null)
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)

  const showDetail = async (itemSeq) => {
    setLoading(true)
    try {
      setDetail(await getDrug(itemSeq))
      setCandidates([])
    } catch (err) {
      setMessage(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleSearch = async (e) => {
    e.preventDefault()
    const q = query.trim()
    if (!q) return
    setDetail(null)
    setCandidates([])
    setMessage('')
    setLoading(true)
    try {
      const res = await searchDrugs(q)
      if (res.status === 'exact') {
        await showDetail(res.item_seq)
      } else if (res.status === 'candidates') {
        setCandidates(res.candidates)
      } else {
        setMessage('찾는 약이 없어요. 이름을 다시 확인해 주세요.')
      }
    } catch (err) {
      setMessage(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className={styles.page}>
      <form className={styles.searchBar} onSubmit={handleSearch}>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="약 이름 (예: 타이레놀)"
        />
        <button type="submit" className="primary" disabled={!query.trim() || loading}>
          검색
        </button>
      </form>

      {message && <p className={styles.message}>{message}</p>}

      {candidates.length > 0 && (
        <ul className={styles.candidates}>
          {candidates.map((c) => (
            <li key={c.item_seq}>
              <button onClick={() => showDetail(c.item_seq)}>{c.item_name}</button>
            </li>
          ))}
        </ul>
      )}

      {detail && (
        <article className={styles.detail}>
          <header className={styles.detailHead}>
            <div>
              <h2>{detail.item_name}</h2>
              <p>
                {detail.entp_name} · {detail.otc_type}
              </p>
            </div>
            <button onClick={() => navigate('/', { state: { draft: `${detail.item_name} ` } })}>
              채팅으로 물어보기
            </button>
          </header>

          {detail.highlights.length > 0 && (
            <ul className={styles.highlights}>
              {detail.highlights.map((h, i) => (
                <li key={i}>{h}</li>
              ))}
            </ul>
          )}

          {detail.notice && <p className={styles.notice}>{detail.notice}</p>}

          <section>
            <h3>성분·함량</h3>
            <ul>
              {detail.ingredients.map((ing, i) => (
                <li key={i}>
                  {ing.mtral_nm} {ing.qnt && `${ing.qnt}${ing.unit ?? ''}`}
                </li>
              ))}
            </ul>
          </section>

          {detail.dur.length > 0 && (
            <section>
              <h3>DUR 주의</h3>
              <ul>
                {detail.dur.map((d, i) => (
                  <li key={i}>
                    <b>{d.source}</b> {d.detail}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {Object.entries(detail.texts).map(([section, body]) => (
            <section key={section}>
              <h3>{SECTION_LABEL[section] ?? section}</h3>
              <p className={styles.body}>{body}</p>
            </section>
          ))}
        </article>
      )}
    </div>
  )
}

export default SearchPage
