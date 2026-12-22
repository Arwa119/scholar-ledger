import { Link } from 'react-router-dom'
import { Async, Avatar, DemoStrip, Plaque, pct, useApi, useAuth } from '../ui.jsx'

const HOME = { admin: '/admin', teacher: '/teacher', sponsor: '/sponsor' }

export default function Public() {
  const q = useApi('/public')
  const { user } = useAuth()
  return (
    <>
      <a href="#main" className="skip">Skip to content</a>
      <DemoStrip />
      <header className="public-top">
        <span className="brand brand-dark">Scholar Ledger</span>
        {user
          ? <Link to={HOME[user.role]} className="btn btn-quiet">Open your page</Link>
          : <Link to="/login" className="btn btn-quiet">Sign in</Link>}
      </header>
      <main className="public-wrap" id="main">
        <Async q={q}>
          {(d) => (
            <>
              <section className="hero">
                <h1>{d.trust_name}</h1>
                <p className="lede">
                  Families in our community fund named scholarships so that children at this school can keep studying.
                  Each fund carries the name of someone the family wanted remembered.
                </p>
              </section>

              {d.funds.length === 0 ? (
                <p className="muted">No funds are listed yet.</p>
              ) : (
                <div className="plaque-grid">
                  {d.funds.map((f) => (
                    <Plaque key={f.id} name={f.name} family={`The ${f.family_name} family, since ${f.established_year}`}>
                      <p className="plaque-desc">{f.description}</p>
                      <p className="plaque-criteria"><strong>Who it supports:</strong> {f.criteria}</p>
                      <div className="plaque-foot">
                        {f.scholars.length > 0 && (
                          <ul className="avatar-row" aria-label="Scholars shown with their parents' agreement">
                            {f.scholars.map((s, i) => (
                              <li key={i} className="avatar-with-name">
                                <Avatar name={s.first_name} initials={s.initials} size="sm" />
                                <span className="small">{s.first_name}</span>
                              </li>
                            ))}
                          </ul>
                        )}
                        <p className="small muted">
                          {f.scholar_count} {f.scholar_count === 1 ? 'scholar' : 'scholars'}
                          {f.avg_attendance_latest != null && <>, {pct(f.avg_attendance_latest)} average attendance last term</>}
                        </p>
                      </div>
                    </Plaque>
                  ))}
                </div>
              )}

              <section className="impact" aria-labelledby="impact-h">
                <h2 id="impact-h">What the funds have done so far</h2>
                <dl className="figures figures-plain">
                  <div><dt>Scholars supported</dt><dd>{d.impact.scholars}</dd></div>
                  <div><dt>Average attendance</dt><dd className="teal">{pct(d.impact.avg_attendance)}</dd></div>
                  <div><dt>Achievements recorded</dt><dd>{d.impact.achievements}</dd></div>
                  <div><dt>Terms reported to families</dt><dd>{d.impact.terms_reported}</dd></div>
                </dl>
                <p className="small muted">
                  First names appear only where parents agreed. The figures include every scholar.
                </p>
              </section>

              <section className="steps" aria-labelledby="steps-h">
                <h2 id="steps-h">How reports reach families</h2>
                <ol>
                  <li>
                    <h3>The teacher records progress</h3>
                    <p>Each term the class teacher notes attendance, a grade band and one thing the child did well. About a minute per child, on a phone.</p>
                  </li>
                  <li>
                    <h3>The school office reviews it</h3>
                    <p>The office looks over each fund and prepares a one-page report with the trust's name on it.</p>
                  </li>
                  <li>
                    <h3>The family receives it</h3>
                    <p>The family gets a private link and a PDF by email or WhatsApp, and can see how attendance has moved from term to term.</p>
                  </li>
                </ol>
              </section>

              <footer className="public-foot">
                <p>Teacher or donor family? <Link to="/login">Sign in</Link> or <Link to="/signup">join with an invite code</Link>.</p>
              </footer>
            </>
          )}
        </Async>
      </main>
    </>
  )
}
