import { useUser } from '../user/userContext.js'

// 상단 "임신 중 · 고혈압 반영 중" 배지
function ProfileBadge() {
  const { username, profile, isGuest } = useUser()

  const items = [
    ...(profile.pregnant ? ['임신 중'] : []),
    ...profile.conditions,
    ...(profile.birth_year ? [`${profile.birth_year}년생`] : []),
  ]

  return (
    <div className="badge">
      <span className="badge-user">{isGuest ? '비회원' : username}</span>
      {items.length > 0 && <span className="badge-profile">{items.join(' · ')} 반영 중</span>}
    </div>
  )
}

export default ProfileBadge
