import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'
import LogoutConfirmModal from './LogoutConfirmModal.jsx'

export default function DashboardLayout({ role, title, subtitle, children }) {
  const navigate = useNavigate()
  const { logout } = useAuth()
  const [confirmOpen, setConfirmOpen] = useState(false)

  const doLogout = useCallback(async () => {
    setConfirmOpen(false)
    await logout()
    navigate(role === 'master' ? '/master-login' : '/user-login', { replace: true })
  }, [logout, navigate, role])

  const askLogout = useCallback(() => {
    setConfirmOpen(true)
  }, [])

  const cancelLogout = useCallback(() => {
    setConfirmOpen(false)
  }, [])

  // Browser back → ask logout confirm instead of leaving
  useEffect(() => {
    const lock = () => {
      window.history.pushState({ dashGuard: true }, '', window.location.href)
    }
    lock()

    const onPopState = () => {
      lock()
      setConfirmOpen(true)
    }

    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])

  return (
    <div className="dash-shell">
      <header className="dash-header">
        <div className="container dash-header-inner">
          <Link to={role === 'master' ? '/master/dashboard' : '/user/dashboard'} className="brand">
            <img src="/logo.png" alt="" className="brand-logo" />
            <div className="brand-text">
              <span className="brand-title">Digital Document Generator</span>
              <span className="brand-sub"> Fast • Secure • Reliable</span>
            </div>
          </Link>

          <div className="dash-header-meta">
            <span className={`dash-role dash-role--${role}`}>{role === 'master' ? 'Master' : 'User'}</span>
            <button type="button" className="btn btn-outline btn-sm" onClick={askLogout}>
              Logout
            </button>
          </div>
        </div>
      </header>

      <main className="dash-main">
        <div className="container">
          {(title || subtitle) && (
            <div className="dash-head reveal">
              {title && <h1>{title}</h1>}
              {subtitle && <p className="lead">{subtitle}</p>}
            </div>
          )}
          {children}
        </div>
      </main>

      <LogoutConfirmModal open={confirmOpen} onYes={doLogout} onNo={cancelLogout} />
    </div>
  )
}
