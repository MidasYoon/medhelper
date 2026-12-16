import { useState } from 'react'
import { login, signup } from '../api/auth.js'
import { CONDITIONS, useUser } from '../user/userContext.js'
import styles from './LoginPage.module.css'

function ProfileForm({ profile, onSave, onMessage }) {
  const [form, setForm] = useState(profile)

  const toggleCondition = (c) => {
    setForm((prev) => ({
      ...prev,
      conditions: prev.conditions.includes(c)
        ? prev.conditions.filter((x) => x !== c)
        : [...prev.conditions, c],
    }))
  }

  const handleSave = async (e) => {
    e.preventDefault()
    onMessage('')
    try {
      await onSave(form)
      onMessage('내 정보를 저장했어요. 모든 답변과 검색에 반영돼요.')
    } catch (err) {
      onMessage(err.message)
    }
  }

  return (
    <form className={styles.form} onSubmit={handleSave}>
      <label className={styles.check}>
        <input
          type="checkbox"
          checked={form.pregnant}
          onChange={(e) => setForm({ ...form, pregnant: e.target.checked })}
        />
        임신 중
      </label>

      <div>
        <div className={styles.label}>지병 (여러 개 선택)</div>
        <div className={styles.conditions}>
          {CONDITIONS.map((c) => (
            <label key={c} className={styles.check}>
              <input
                type="checkbox"
                checked={form.conditions.includes(c)}
                onChange={() => toggleCondition(c)}
              />
              {c}
            </label>
          ))}
        </div>
      </div>

      <label>
        <div className={styles.label}>출생연도</div>
        <input
          type="number"
          value={form.birth_year ?? ''}
          onChange={(e) =>
            setForm({ ...form, birth_year: e.target.value ? Number(e.target.value) : null })
          }
          placeholder="예: 1958"
        />
      </label>

      <button type="submit" className="primary">
        저장
      </button>
    </form>
  )
}

function LoginPage() {
  const { username, profile, isGuest, saveProfile, loginAs, logout } = useUser()
  const [loginId, setLoginId] = useState('')
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState('')

  const handleLogin = async (e) => {
    e.preventDefault()
    setMessage('')
    try {
      const res = await login(loginId, password)
      loginAs(res.login_id, res.token)
      setPassword('')
    } catch (err) {
      setMessage(err.message)
    }
  }

  // 같은 아이디 · 비밀번호 칸으로 가입. 자동 로그인은 하지 않음
  const handleSignup = async () => {
    setMessage('')
    try {
      await signup(loginId, password)
      setMessage('회원가입 되었습니다. 로그인해 주세요.')
    } catch (err) {
      setMessage(err.message)  // 서버 문구 그대로 (409 이미 있는 아이디 등)
    }
  }

  return (
    <div className={styles.page}>
      <section className={styles.box}>
        <h2>로그인</h2>
        {isGuest ? (
          <form className={styles.form} onSubmit={handleLogin}>
            <input value={loginId} onChange={(e) => setLoginId(e.target.value)} placeholder="아이디" />
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="비밀번호"
            />
            <div className={styles.buttons}>
              <button type="submit" className="primary" disabled={!loginId || !password}>
                로그인
              </button>
              <button type="button" onClick={handleSignup} disabled={!loginId || !password}>
                회원가입
              </button>
            </div>
          </form>
        ) : (
          <div className={styles.row}>
            <span>
              <b>{username}</b> 님으로 로그인 중
            </span>
            <button onClick={logout}>로그아웃</button>
          </div>
        )}
      </section>

      <section className={styles.box}>
        <h2>내 정보</h2>
        {isGuest ? (
          // 비로그인은 저장하면 401 이라 폼 대신 안내
          <p className={styles.help}>로그인하면 내 정보를 저장할 수 있어요.</p>
        ) : (
          <>
            <p className={styles.help}>
              임신 여부와 지병을 고르면 모든 답변과 약품 검색에 반영돼요. 로그아웃하면 지워져요.
            </p>
            {/* 서버에서 내 정보를 다시 받으면 key 가 바뀌어 폼이 새로 그려짐 */}
            <ProfileForm
              key={JSON.stringify(profile)}
              profile={profile}
              onSave={saveProfile}
              onMessage={setMessage}
            />
          </>
        )}
      </section>

      {message && <p className={styles.message}>{message}</p>}
    </div>
  )
}

export default LoginPage
