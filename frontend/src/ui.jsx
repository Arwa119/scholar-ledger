import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { NavLink, Link } from 'react-router-dom'
import { api } from './api.js'

/* ---------- auth + toasts ---------- */

export const AuthContext = createContext(null)
export const useAuth = () => useContext(AuthContext)

const ToastContext = createContext(() => {})
export const useToast = () => useContext(ToastContext)

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const push = useCallback((text, kind = 'ok') => {
    const id = Math.random()
    setToasts((t) => [...t.slice(-1), { id, text, kind }]) // at most two on screen, so they never pile over row buttons
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), kind === 'error' ? 6000 : 3000)
  }, [])
  return (
    <ToastContext.Provider value={push}>
      {children}
      <div className="toasts" aria-live="polite" role="status">
        {toasts.map((t) => (
          <div key={t.id} className={`toast toast-${t.kind}`}>{t.text}</div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

/* ---------- data loading ---------- */

export function useApi(path) {
  const [state, setState] = useState({ data: null, error: null, loading: true })
  const [n, setN] = useState(0)
  useEffect(() => {
    if (!path) return
    let live = true
    setState((s) => ({ ...s, loading: true, error: null }))
    api.get(path).then(
      (data) => live && setState({ data, error: null, loading: false }),
      (error) => live && setState({ data: null, error, loading: false })
    )
    return () => { live = false }
  }, [path, n])
  return { ...state, reload: () => setN((x) => x + 1) }
}

export function Loading({ text = 'Loading…' }) {
  return <p className="muted loading" role="status">{text}</p>
}

export function ErrorBox({ error, onRetry }) {
  return (
    <div className="error-box" role="alert">
      <p>{error?.message || 'Something went wrong.'}</p>
      {onRetry && <button className="btn btn-quiet" onClick={onRetry}>Try again</button>}
    </div>
  )
}

/** Renders loading / error, else children(data). */
export function Async({ q, children }) {
  if (q.loading && !q.data) return <Loading />
  if (q.error) return <ErrorBox error={q.error} onRetry={q.reload} />
  return children(q.data)
}

export function Empty({ children }) {
  return <div className="empty">{children}</div>
}

/* ---------- formatting ---------- */

const dateFmt = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
const dateTimeFmt = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' })
// Backend datetimes are naive UTC; treat them as UTC.
const toDate = (s) => new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(s) || s.length <= 10 ? s : s + 'Z')
export const fmtDate = (s) => (s ? dateFmt.format(toDate(s)) : '')
export const fmtDateTime = (s) => (s ? dateTimeFmt.format(toDate(s)) : '')
export const pct = (n) => (n === null || n === undefined ? 'No data' : `${Math.round(n)}%`)

export async function copyText(text, toast, label = 'Copied') {
  try {
    await navigator.clipboard.writeText(text)
    toast(label)
  } catch {
    window.prompt('Copy this:', text)
  }
}

/* ---------- small visual pieces ---------- */

const TINTS = ['tint-kashi', 'tint-teal', 'tint-marigold']
export function Avatar({ name, initials, size = 'md' }) {
  const ini = initials || name.split(/\s+/).map((p) => p[0]).join('').slice(0, 2).toUpperCase()
  let h = 0
  for (const c of name || ini) h = (h * 31 + c.charCodeAt(0)) >>> 0
  return <span className={`avatar avatar-${size} ${TINTS[h % 3]}`} aria-hidden="true">{ini}</span>
}

export function Plaque({ name, family, children, as: H = 'h2', className = '' }) {
  return (
    <section className={`plaque ${className}`}>
      <H className="plaque-name">{name}</H>
      {family && <p className="plaque-family">{family}</p>}
      {children}
    </section>
  )
}

export function Meter({ done, total, label }) {
  const p = total ? Math.round((done / total) * 100) : 0
  return (
    <div className="meter-wrap">
      <div className="meter" role="progressbar" aria-valuemin={0} aria-valuemax={total} aria-valuenow={done} aria-label={label}>
        <div className="meter-fill" style={{ width: `${p}%` }} />
      </div>
      <p className="meter-text"><strong>{done}</strong> of {total} {label}</p>
    </div>
  )
}

/** Attendance trend across terms. points: [{term_name, avg_attendance}] */
export function TrendChart({ points }) {
  const pts = points.filter((p) => p.avg_attendance !== null && p.avg_attendance !== undefined)
  if (pts.length === 0) return <p className="muted">No attendance recorded yet.</p>
  const W = 320, H = 120, padX = 28, top = 18, bottom = 28
  const min = Math.max(0, Math.min(...pts.map((p) => p.avg_attendance)) - 10)
  const max = 100
  const x = (i) => (pts.length === 1 ? W / 2 : padX + (i * (W - padX * 2)) / (pts.length - 1))
  const y = (v) => top + ((max - v) / (max - min || 1)) * (H - top - bottom)
  const line = pts.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.avg_attendance).toFixed(1)}`).join(' ')
  const desc = pts.map((p) => `${p.term_name}: ${Math.round(p.avg_attendance)}%`).join(', ')
  return (
    <svg className="trend" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Average attendance by term. ${desc}`}>
      <line x1={padX - 10} x2={W - padX + 10} y1={H - bottom} y2={H - bottom} className="trend-axis" />
      <path d={line} className="trend-line" />
      {pts.map((p, i) => (
        <g key={p.term_name}>
          <circle cx={x(i)} cy={y(p.avg_attendance)} r="4" className="trend-dot" />
          <text x={x(i)} y={y(p.avg_attendance) - 9} textAnchor="middle" className="trend-val">{Math.round(p.avg_attendance)}%</text>
          <text x={x(i)} y={H - 8} textAnchor={pts.length > 1 && i === 0 ? 'start' : pts.length > 1 && i === pts.length - 1 ? 'end' : 'middle'} className="trend-label">{p.term_name}</text>
        </g>
      ))}
    </svg>
  )
}

const BANDS = ['A', 'B', 'C', 'D', 'E']
export function GradeBar({ bands }) {
  const total = BANDS.reduce((s, b) => s + (bands?.[b] || 0), 0)
  if (!total) return <p className="muted">No grades recorded yet.</p>
  return (
    <div>
      <div className="gradebar" role="img" aria-label={BANDS.map((b) => `${bands[b] || 0} at ${b}`).join(', ')}>
        {BANDS.filter((b) => bands[b]).map((b) => (
          <span key={b} className={`gb gb-${b}`} style={{ flexGrow: bands[b] }}>{b}</span>
        ))}
      </div>
      <p className="gradebar-key muted">
        {BANDS.map((b) => `${b}: ${bands[b] || 0}`).join(', ')}
      </p>
    </div>
  )
}

/** Image that may need the bearer token (photos endpoint). */
export function AuthImg({ src, alt, ...rest }) {
  const [url, setUrl] = useState(null)
  useEffect(() => {
    if (!src) return
    let obj
    let live = true
    api.blob(src.replace(/^\/api/, '')).then(
      (b) => { if (live) { obj = URL.createObjectURL(b); setUrl(obj) } },
      () => {}
    )
    return () => { live = false; if (obj) URL.revokeObjectURL(obj) }
  }, [src])
  return url ? <img src={url} alt={alt} {...rest} /> : <span className="img-placeholder" {...rest} />
}

/* ---------- page chrome ---------- */

export function DemoStrip() {
  return <div className="demo-strip">Demo version. All names and figures are made up.</div>
}

const NAV = {
  admin: [
    ['/admin', 'Overview', true],
    ['/admin/reports', 'Term reports'],
    ['/admin/funds', 'Funds'],
    ['/admin/scholars', 'Scholars'],
    ['/admin/people', 'People and invites'],
    ['/admin/terms', 'Terms'],
    ['/admin/outbox', 'Outbox'],
    ['/admin/export', 'Annual report export'],
  ],
  teacher: [['/teacher', 'My scholars', true]],
  sponsor: [['/sponsor', 'Our fund', true]],
}
const ROLE_LABEL = { admin: 'School office', teacher: 'Teacher', sponsor: 'Donor family' }

export function AppShell({ children }) {
  const { user, signOut } = useAuth()
  const [open, setOpen] = useState(false)
  const mainRef = useRef(null)
  return (
    <>
      <a href="#main" className="skip">Skip to content</a>
      <DemoStrip />
      <div className="shell">
        <aside className="side">
          <div className="side-top">
            <Link to="/" className="brand">Scholar Ledger</Link>
            <button
              className="menu-btn"
              aria-expanded={open}
              aria-controls="side-nav"
              onClick={() => setOpen((o) => !o)}
            >
              {open ? 'Close' : 'Menu'}
            </button>
          </div>
          <div id="side-nav" className={`side-body ${open ? 'open' : ''}`}>
            <nav aria-label="Main">
              {NAV[user.role].map(([to, label, end]) => (
                <NavLink key={to} to={to} end={end} onClick={() => setOpen(false)}>{label}</NavLink>
              ))}
            </nav>
            <div className="side-user">
              <p className="side-name">{user.name}</p>
              <p className="side-role">{user.role === 'sponsor' && user.fund_name ? user.fund_name : ROLE_LABEL[user.role]}</p>
              <button className="btn-link-light" onClick={signOut}>Sign out</button>
            </div>
          </div>
        </aside>
        <main id="main" ref={mainRef} className="main" tabIndex={-1}>{children}</main>
      </div>
    </>
  )
}

export function PageHead({ title, sub, children }) {
  return (
    <header className="page-head">
      <div>
        <h1>{title}</h1>
        {sub && <p className="page-sub">{sub}</p>}
      </div>
      {children && <div className="page-actions">{children}</div>}
    </header>
  )
}

/** Side panel for add/edit forms. */
export function Panel({ title, onClose, children }) {
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div className="panel-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="panel" role="dialog" aria-modal="true" aria-labelledby="panel-title">
        <div className="panel-head">
          <h2 id="panel-title">{title}</h2>
          <button className="btn btn-quiet" onClick={onClose}>Close</button>
        </div>
        {children}
      </div>
    </div>
  )
}

export function TermPicker({ terms, value, onChange, allowAll }) {
  return (
    <label className="inline-field">
      <span>Term</span>
      <select value={value ?? ''} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}>
        {allowAll && <option value="">All terms</option>}
        {terms.map((t) => (
          <option key={t.id} value={t.id}>{t.name}{t.is_current ? ' (current)' : ''}</option>
        ))}
      </select>
    </label>
  )
}
