import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import { DemoStrip, useAuth } from '../ui.jsx'

const DEMOS = [
  ['School office', 'admin@demo.pk', 'Funds, term reports and sending'],
  ['Teacher', 'teacher@demo.pk', 'Fill in this term’s progress'],
  ['Donor family', 'sponsor@demo.pk', 'The Qureshi family’s fund'],
]

export default function Login() {
  const { signIn } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState('')

  async function go(mail, pass, which) {
    if (!mail || !pass) { setError('Enter your email and password.'); return }
    setBusy(which)
    setError('')
    try {
      signIn(await api.post('/auth/login', { email: mail, password: pass }))
    } catch (err) {
      setError(err.message)
      setBusy(null)
    }
  }

  return (
    <>
      <DemoStrip />
      <main className="auth-page" id="main">
        <div className="auth-card">
          <Link to="/" className="brand brand-dark">Scholar Ledger</Link>
          <h1>Sign in</h1>
          <form onSubmit={(ev) => { ev.preventDefault(); go(email.trim(), password, 'form') }} noValidate>
            <label className="field">
              <span>Email</span>
              <input type="email" name="email" autoComplete="email" spellCheck={false}
                value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@school.pk…" />
            </label>
            <label className="field">
              <span>Password</span>
              <input type="password" name="password" autoComplete="current-password"
                value={password} onChange={(e) => setPassword(e.target.value)} />
            </label>
            {error && <p className="field-error" role="alert">{error}</p>}
            <button className="btn btn-primary btn-block" disabled={!!busy}>
              {busy === 'form' ? 'Signing in…' : 'Sign in'}
            </button>
          </form>
          <p className="small">Have an invite code? <Link to="/signup">Create your account</Link></p>

          <section className="demo-logins" aria-labelledby="demo-h">
            <h2 id="demo-h" className="h3">Try a demo account</h2>
            <p className="small muted">One click signs you in. Everything inside is made up.</p>
            <div className="demo-buttons">
              {DEMOS.map(([label, mail, hint]) => (
                <button key={mail} type="button" className="demo-btn" disabled={!!busy} onClick={() => go(mail, 'demo1234', mail)}>
                  <strong>{busy === mail ? 'Signing in…' : label}</strong>
                  <span className="small muted">{hint}</span>
                </button>
              ))}
            </div>
          </section>
        </div>
      </main>
    </>
  )
}
