import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { sendChat } from '../api/chat.js'
import JudgementCard from '../components/JudgementCard.jsx'
import { useUser } from '../user/userContext.js'
import styles from './ChatPage.module.css'

const EXAMPLES = [
  '판콜에이랑 타이레놀 같이 먹어도 돼?',
  '타이레놀 몇 시간 간격으로 먹어?',
  '임신 중인데 판콜에이 먹어도 돼?',
]

function ChatPage() {
  const { username } = useUser()
  const location = useLocation()
  // 약품 검색에서 "채팅으로 물어보기"로 넘어오면 약 이름을 입력창에 채움
  const [input, setInput] = useState(location.state?.draft ?? '')
  const [messages, setMessages] = useState([]) // { role: user | bot | error, text, judgement?, candidates?, sources? }
  const [loading, setLoading] = useState(false)
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const push = (msg) => setMessages((prev) => [...prev, msg])

  const send = async (text) => {
    const message = text.trim()
    if (!message || loading) return
    push({ role: 'user', text: message })
    setInput('')
    setLoading(true)
    try {
      const res = await sendChat(message, username)
      push({
        role: 'bot',
        text: res.answer,
        judgement: res.judgement,
        candidates: res.candidates,
        sources: res.sources,
      })
    } catch (err) {
      push({ role: 'error', text: err.message })
    } finally {
      setLoading(false)
    }
  }

  const handleSubmit = (e) => {
    e.preventDefault()
    send(input)
  }

  // Enter 전송, Shift + Enter 줄바꿈
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) handleSubmit(e)
  }

  return (
    <div className={styles.page}>
      <div className={styles.log}>
        {messages.length === 0 && (
          <div className={styles.intro}>
            <h2>함께 먹는 약을 물어보세요</h2>
            <p>약 이름을 여러 개 넣으면 같이 먹어도 되는지 공공 데이터로 확인해 드려요.</p>
            <div className={styles.examples}>
              {EXAMPLES.map((ex) => (
                <button key={ex} onClick={() => send(ex)}>
                  {ex}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={`${styles.msg} ${styles[msg.role]}`}>
            {msg.judgement && <JudgementCard judgement={msg.judgement} />}

            <div className={styles.bubble}>{msg.text}</div>

            {msg.candidates?.length > 0 && (
              <div className={styles.candidates}>
                <span>어떤 약인가요?</span>
                {msg.candidates.map((c) => (
                  <button key={c.item_seq} onClick={() => send(c.item_name)} disabled={loading}>
                    {c.item_name}
                  </button>
                ))}
              </div>
            )}

            {msg.sources?.length > 0 && (
              <details className={styles.sources}>
                <summary>출처</summary>
                <ul>
                  {msg.sources.map((s, j) => (
                    <li key={j}>{s}</li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        ))}

        {loading && (
          <div className={`${styles.msg} ${styles.bot}`}>
            <div className={`${styles.bubble} ${styles.typing}`}>
              <span />
              <span />
              <span />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form className={styles.composer} onSubmit={handleSubmit}>
        <textarea
          rows={2}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="예: 판콜에이랑 타이레놀 같이 먹어도 돼? (Enter 전송)"
          disabled={loading}
        />
        <button type="submit" className="primary" disabled={!input.trim() || loading}>
          전송
        </button>
      </form>
    </div>
  )
}

export default ChatPage
