import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { login, signup } from '../api/auth.js'
import { CONDITIONS, useUser } from '../user/userContext.js'
import styles from './LoginPage.module.css'

function ProfileForm({ profile, onSave, onMessage }) {
  const [form, setForm] = useState(profile)
  const navigate = useNavigate()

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
      navigate('/')  // 저장하면 복약 상담으로 (저장 여부는 상단 배지로 보임)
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
  const { profile, isGuest, saveProfile, loginAs } = useUser()
  const [loginId, setLoginId] = useState('')
  const [password, setPassword] = useState('')
  const [passwordCheck, setPasswordCheck] = useState('')
  const [isSignup, setIsSignup] = useState(false)  // true 면 회원가입 폼
  const [message, setMessage] = useState('')

  const isEmpty = () => {
    if (loginId && password) return false
    setMessage('아이디와 비밀번호를 입력해 주세요')
    return true
  }

  // 로그인 폼 ↔ 회원가입 폼
  const changeForm = (signupForm) => {
    setIsSignup(signupForm)
    setPassword('')
    setPasswordCheck('')
    setMessage('')
  }

  const handleLogin = async (e) => {
    e.preventDefault()
    setMessage('')
    if (isEmpty()) return
    try {
      const res = await login(loginId, password)
      loginAs(res.login_id, res.token)
      setPassword('')
    } catch (err) {
      setMessage(err.message)
    }
  }

  // 가입이 끝나면 로그인 폼으로 돌아감. 자동 로그인은 하지 않음
  const handleSignup = async (e) => {
    e.preventDefault()
    setMessage('')
    if (isEmpty()) return
    if (password !== passwordCheck) {
      setMessage('비밀번호가 서로 달라요')
      return
    }
    try {
      await signup(loginId, password)
      changeForm(false)
      setMessage('회원가입 되었습니다. 로그인해 주세요.')
    } catch (err) {
      setMessage(err.message)  // 서버 문구 그대로 (409 이미 있는 아이디 등)
    }
  }

  return (
    <div className={styles.page}>
      {/* 로그인 뒤에는 상단 계정 메뉴가 있어서 로그인 칸을 숨김 */}
      {isGuest && (
        <section className={styles.box}>
          <h2>{isSignup ? '회원가입' : '로그인'}</h2>
          {isSignup && (
            <form className={styles.form} onSubmit={handleSignup}>
              <input value={loginId} onChange={(e) => setLoginId(e.target.value)} placeholder="아이디" />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="비밀번호"
              />
              <input
                type="password"
                value={passwordCheck}
                onChange={(e) => setPasswordCheck(e.target.value)}
                placeholder="비밀번호 확인"
              />
              <div className={styles.buttons}>
                <button type="submit" className="primary">
                  가입하기
                </button>
                <button type="button" onClick={() => changeForm(false)}>
                  로그인으로 돌아가기
                </button>
              </div>
            </form>
          )}
          {!isSignup && (
            <form className={styles.form} onSubmit={handleLogin}>
              <input value={loginId} onChange={(e) => setLoginId(e.target.value)} placeholder="아이디" />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="비밀번호"
              />
              <div className={styles.buttons}>
                <button type="submit" className="primary">
                  로그인
                </button>
                <button type="button" onClick={() => changeForm(true)}>
                  회원가입
                </button>
              </div>
            </form>
          )}
        </section>
      )}

      <section className={styles.box}>
        <h2>내 정보</h2>
        {isGuest ? (
          // 비로그인은 저장하면 401 이라 폼 대신 안내
          <p className={styles.help}>로그인하면 내 정보를 저장할 수 있어요.</p>
        ) : (
          <>
            {/* 출생연도가 없으면 아직 입력하지 않은 것으로 봄 (임신 · 지병은 빈 값이 '해당 없음'과 같아서) */}
            {profile.birth_year ? (
              <p className={styles.help}>
                임신 여부와 지병을 고르면 모든 답변과 약품 검색에 반영돼요. 로그아웃하면 지워져요.
              </p>
            ) : (
              <div className={styles.notice}>
                <b>정확하고 안전한 안내를 위해 내 정보를 입력해 주세요</b>
                <p>
                  임신 여부, 지병, 나이에 따라 주의해야 할 약이 달라져요. 입력하지 않으면 이런
                  주의 사항을 빠뜨리고 안내할 수 있어요.
                </p>
                <p>
                  해당하는 항목이 없으면 출생연도만 입력하고 저장해 주세요. 내 정보는 로그아웃하면
                  지워지니 로그인할 때마다 확인해 주세요.
                </p>
              </div>
            )}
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
