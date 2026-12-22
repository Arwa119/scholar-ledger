import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api.js'
import { DemoStrip, useAuth } from '../ui.jsx'

export default function Signup() {
  const { signIn } = useAuth()
  const [params] = useSearchParams()
  const [code, setCode] = useState((params.get('code') || '').toUpperCase())
  const [invite, setInvite] = useState(null)
  const [checking, setChecking] = useState(false)
  const [codeError, setCodeError] = useState('')
  const [f, setF] = useState({ name: '', email: '', phone: '', password: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function check(c) {
    const clean = c.trim().toUpperCase()
    if (!clean) { setCodeError('Enter the invite code from the school office.'); return }
    setChecking(true)
    setCodeError('')
    try {
      setInvite(await api.get(`/auth/invite/${encodeURIComponent(clean)}`))
    } catch (err) {
      setInvite(null)
      setCodeError(err.status === 404
        ? 'That invite code is not valid or has already been used. Ask the school office for a new one.'
        : err.message)
    } finally {
      setChecking(false)
    }
  }

  useEffect(() => {
    const c = params.get('code')
    if (c) check(c)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  async function submit(e) {
    e.preventDefault()
    if (!f.name.trim() || !f.email.trim()) { setError('Enter your name and email.'); return }
    if (f.password.length < 8) { setError('Use at least 8 characters for the password.'); return }
    setBusy(true)
    setError('')
    try {
      signIn(await api.post('/auth/signup', {
        code: code.trim().toUpperCase(),
        name: f.name.trim(),
        email: f.email.trim(),
        password: f.password,
        phone: f.phone.trim(),
      }))
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  return (
    <>
      <DemoStrip />
      <main className="auth-page" id="main">
        <div className="auth-card">
          <Link to="/" className="brand brand-dark">Scholar Ledger</Link>
          <h1>Create your account</h1>
          {!invite ? (
            <form onSubmit={(e) => { e.preventDefault(); check(code) }} noValidate>
              <p>The school office gives each teacher and donor family an invite code.</p>
              <label className="field">
                <span>Invite code</span>
                <input name="code" autoComplete="off" spellCheck={false} value={code}
                  onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="TEACH-2027…"
                  aria-invalid={!!codeError} aria-describedby={codeError ? 'code-err' : undefined} />
              </label>
              {codeError && <p id="code-err" className="field-error" role="alert">{codeError}</p>}
              <button className="btn btn-primary btn-block" disabled={checking}>{checking ? 'Checking…' : 'Check code'}</button>
              <p className="small muted">For the demo, try TEACH-2027 or FAMILY-2027.</p>
            </form>
          ) : (
            <form onSubmit={submit} noValidate>
              <div className="joining">
                <p>
                  {invite.role === 'sponsor' && (invite.family_name
                    ? <>You are joining as the <strong>{invite.family_name} family</strong> for <strong>{invite.fund_name}</strong>.</>
                    : <>You are joining as a donor family for <strong>{invite.fund_name}</strong>.</>)}
                  {invite.role === 'teacher' && <>You are joining as a <strong>teacher</strong>.</>}
                  {invite.role === 'admin' && <>You are joining the <strong>school office</strong>.</>}
                </p>
                <button type="button" className="btn-link" onClick={() => setInvite(null)}>Use a different code</button>
              </div>
              <label className="field">
                <span>{invite.role === 'sponsor' ? 'Family or contact name' : 'Your name'}</span>
                <input name="name" autoComplete="name" value={f.name} onChange={set('name')} />
              </label>
              <label className="field">
                <span>Email</span>
                <input type="email" name="email" autoComplete="email" spellCheck={false} value={f.email} onChange={set('email')} placeholder="name@example.pk…" />
              </label>
              <label className="field">
                <span>Phone <span className="muted">(optional)</span></span>
                <input type="tel" name="phone" autoComplete="tel" value={f.phone} onChange={set('phone')} placeholder="0300-0000000…" />
              </label>
              <label className="field">
                <span>Password</span>
                <input type="password" name="password" autoComplete="new-password" value={f.password} onChange={set('password')} aria-describedby="pw-hint" />
                <span id="pw-hint" className="small muted">At least 8 characters.</span>
              </label>
              {error && <p className="field-error" role="alert">{error}</p>}
              <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Creating account…' : 'Create account'}</button>
            </form>
          )}
          <p className="small">Already have an account? <Link to="/login">Sign in</Link></p>
        </div>
      </main>
    </>
  )
}
