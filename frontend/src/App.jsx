import { Link, NavLink, Route, Routes } from 'react-router-dom'
import ProfileBadge from './components/ProfileBadge.jsx'
import ChatPage from './pages/ChatPage.jsx'
import LoginPage from './pages/LoginPage.jsx'
import SearchPage from './pages/SearchPage.jsx'
import UserProvider from './user/UserProvider.jsx'

// 화면 주소는 API 주소(/chat, /drugs, /auth, /profile)와 겹치지 않게 정함
function App() {
  return (
    <UserProvider>
      <div className="app">
        <header className="header">
          {/* 로고를 누르면 복약 상담으로 */}
          <Link to="/" className="logo">
            <img src="/logo.svg" alt="" />
            <h1>복약 도우미</h1>
          </Link>
          <nav className="nav">
            <NavLink to="/" end>
              복약 상담
            </NavLink>
            <NavLink to="/search">약품 검색</NavLink>
          </nav>
          <ProfileBadge />
        </header>
        <main className="main">
          <Routes>
            <Route path="/" element={<ChatPage />} />
            <Route path="/search" element={<SearchPage />} />
            <Route path="/login" element={<LoginPage />} />
          </Routes>
        </main>
        <footer className="footer">
          참고용이며 정확한 복약 지도는 약사 또는 의사와 상담하세요.
        </footer>
      </div>
    </UserProvider>
  )
}

export default App
