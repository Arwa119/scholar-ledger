import { useCallback, useEffect, useState } from 'react'
import { Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { api, getToken, setToken } from './api.js'
import { AppShell, AuthContext, Loading, ToastProvider, useAuth } from './ui.jsx'
import Public from './pages/Public.jsx'
import Login from './pages/Login.jsx'
import Signup from './pages/Signup.jsx'
import Share from './pages/Share.jsx'
import AdminHome from './pages/AdminHome.jsx'
import AdminFunds from './pages/AdminFunds.jsx'
import AdminFund from './pages/AdminFund.jsx'
import AdminScholars from './pages/AdminScholars.jsx'
import AdminPeople from './pages/AdminPeople.jsx'
import AdminTerms from './pages/AdminTerms.jsx'
import AdminReports from './pages/AdminReports.jsx'
import AdminReport from './pages/AdminReport.jsx'
import AdminOutbox from './pages/AdminOutbox.jsx'
import AdminExport from './pages/AdminExport.jsx'
import TeacherHome from './pages/TeacherHome.jsx'
import TeacherEntry from './pages/TeacherEntry.jsx'
import SponsorHome from './pages/SponsorHome.jsx'

export const HOME = { admin: '/admin', teacher: '/teacher', sponsor: '/sponsor' }

function Guard({ role, children }) {
  const { user } = useAuth()
  const loc = useLocation()
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />
  if (user.role !== role) return <Navigate to={HOME[user.role]} replace />
  return <AppShell>{children}</AppShell>
}

export default function App() {
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(!getToken())
  const navigate = useNavigate()
  const { pathname } = useLocation()

  useEffect(() => { window.scrollTo(0, 0) }, [pathname])

  useEffect(() => {
    if (!getToken()) return
    api.get('/me').then(setUser, () => setToken(null)).finally(() => setReady(true))
  }, [])

  useEffect(() => {
    const out = () => { setUser(null); navigate('/login', { replace: true }) }
    window.addEventListener('sl-signed-out', out)
    return () => window.removeEventListener('sl-signed-out', out)
  }, [navigate])

  const signIn = useCallback(({ token, user }) => {
    setToken(token)
    setUser(user)
    navigate(HOME[user.role], { replace: true })
  }, [navigate])

  const signOut = useCallback(() => {
    setToken(null)
    setUser(null)
    navigate('/login', { replace: true })
  }, [navigate])

  if (!ready) return <Loading text="Opening Scholar Ledger…" />

  return (
    <AuthContext.Provider value={{ user, signIn, signOut }}>
      <ToastProvider>
        <Routes>
          <Route path="/" element={<Public />} />
          <Route path="/login" element={user ? <Navigate to={HOME[user.role]} replace /> : <Login />} />
          <Route path="/signup" element={user ? <Navigate to={HOME[user.role]} replace /> : <Signup />} />
          <Route path="/r/:token" element={<Share />} />

          <Route path="/admin" element={<Guard role="admin"><AdminHome /></Guard>} />
          <Route path="/admin/funds" element={<Guard role="admin"><AdminFunds /></Guard>} />
          <Route path="/admin/funds/:id" element={<Guard role="admin"><AdminFund /></Guard>} />
          <Route path="/admin/scholars" element={<Guard role="admin"><AdminScholars /></Guard>} />
          <Route path="/admin/people" element={<Guard role="admin"><AdminPeople /></Guard>} />
          <Route path="/admin/terms" element={<Guard role="admin"><AdminTerms /></Guard>} />
          <Route path="/admin/reports" element={<Guard role="admin"><AdminReports /></Guard>} />
          <Route path="/admin/reports/:fundId/:termId" element={<Guard role="admin"><AdminReport /></Guard>} />
          <Route path="/admin/outbox" element={<Guard role="admin"><AdminOutbox /></Guard>} />
          <Route path="/admin/export" element={<Guard role="admin"><AdminExport /></Guard>} />

          <Route path="/teacher" element={<Guard role="teacher"><TeacherHome /></Guard>} />
          <Route path="/teacher/entry/:scholarId" element={<Guard role="teacher"><TeacherEntry /></Guard>} />

          <Route path="/sponsor" element={<Guard role="sponsor"><SponsorHome /></Guard>} />

          <Route path="*" element={<NotFound />} />
        </Routes>
      </ToastProvider>
    </AuthContext.Provider>
  )
}

function NotFound() {
  return (
    <div className="center-page">
      <h1>Page not found</h1>
      <p>That address does not match any page. <a href="/">Go to the scholarship page</a>.</p>
    </div>
  )
}
