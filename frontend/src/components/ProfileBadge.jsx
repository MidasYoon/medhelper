import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { useUser } from '../user/userContext.js'

// 상단 "임신 중 · 고혈압 반영 중" 배지 + 로그인 / 계정 메뉴
function ProfileBadge() {
  const { username, profile, isGuest, logout } = useUser()
  const [open, setOpen] = useState(false)  // 계정 메뉴 열림
  const menuRef = useRef(null)

  // 메뉴 바깥을 누르면 닫힘
  useEffect(() => {
    if (!open) return
    const close = (e) => {
      if (!menuRef.current.contains(e.target)) setOpen(false)
    }
    document.addEventListener('click', close)
    return () => document.removeEventListener('click', close)
  }, [open])

  const items = [
    ...(profile.pregnant ? ['임신 중'] : []),
    ...profile.conditions,
    ...(profile.birth_year ? [`${profile.birth_year}년생`] : []),
  ]

  const handleLogout = () => {
    setOpen(false)
    logout()
  }

  return (
    <div className="badge">
      {items.length > 0 && <span className="badge-profile">{items.join(' · ')} 반영 중</span>}
      {isGuest ? (
        <Link to="/login" className="badge-login">
          로그인
        </Link>
      ) : (
        <div className="account" ref={menuRef}>
          <button className="account-button" onClick={() => setOpen(!open)}>
            {username} 님 ▾
          </button>
          {open && (
            <div className="account-menu">
              <Link to="/login" onClick={() => setOpen(false)}>
                내 정보
              </Link>
              <button onClick={handleLogout}>로그아웃</button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

export default ProfileBadge
