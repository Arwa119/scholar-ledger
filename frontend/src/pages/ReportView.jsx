import { Avatar, AuthImg, GradeBar, Plaque, TrendChart, fmtDate, pct } from '../ui.jsx'

/** The family's view of one fund's term report. Used by the share link, sponsor home and admin preview. */
export default function ReportView({ data, actions, headingLevel = 'h1' }) {
  const { fund, term, summary, trend, scholars, pending, hidden_count, report } = data
  const done = scholars.filter((s) => s.attendance_pct !== null && s.attendance_pct !== undefined)
  const waiting = scholars.filter((s) => s.attendance_pct === null || s.attendance_pct === undefined)
  return (
    <article className="report">
      <Plaque name={fund.name} family={`Supported by the ${fund.family_name} family`} as={headingLevel} className="plaque-lg">
        <p className="plaque-term">
          {term.name} term report
          {report?.generated_at && <span className="muted">, prepared {fmtDate(report.generated_at)}</span>}
        </p>
        {actions && <div className="plaque-actions">{actions}</div>}
      </Plaque>

      <dl className="figures">
        <div><dt>Scholars</dt><dd>{summary.scholars}</dd></div>
        <div><dt>Average attendance</dt><dd className="teal">{pct(summary.avg_attendance)}</dd></div>
        <div><dt>Achievements this term</dt><dd>{summary.achievements}</dd></div>
      </dl>

      <div className="report-charts">
        <section>
          <h2 className="h3">Attendance across terms</h2>
          <TrendChart points={trend} />
        </section>
        <section>
          <h2 className="h3">Grades this term</h2>
          <GradeBar bands={summary.grade_bands} />
        </section>
      </div>

      <section>
        <h2 className="h3">The scholars</h2>
        {done.length === 0 && waiting.length === 0 && hidden_count === 0 && (
          <p className="muted">No scholars are listed for this fund yet.</p>
        )}
        <ul className="ledger scholar-ledger">
          {done.map((s) => (
            <li key={s.initials + s.first_name} className="sl-row">
              <Avatar name={`${s.first_name} ${s.last_initial}`} initials={s.initials} />
              <div className="sl-who">
                <p className="sl-name">{s.first_name} {s.last_initial}.</p>
                <p className="muted small">{s.class_name}</p>
              </div>
              <div className="sl-nums">
                <span className="num teal" title="Attendance">{s.attendance_pct}%</span>
                <span className="grade-chip" title="Grade band">{s.grade_band}</span>
              </div>
              <div className="sl-text">
                <p className="achievement">{s.achievement}</p>
                {s.note && <p className="muted small">{s.note}</p>}
              </div>
              {s.photo_url && <AuthImg src={s.photo_url} alt={`Photo shared for ${s.first_name}`} className="sl-photo" width="72" height="72" />}
            </li>
          ))}
          {waiting.map((s) => (
            <li key={s.initials + s.first_name} className="sl-row sl-pending">
              <Avatar name={`${s.first_name} ${s.last_initial}`} initials={s.initials} />
              <div className="sl-who">
                <p className="sl-name">{s.first_name} {s.last_initial}.</p>
                <p className="muted small">{s.class_name}</p>
              </div>
              <p className="muted small sl-text">The teacher has not added this term's progress yet.</p>
            </li>
          ))}
        </ul>
        {hidden_count > 0 && (
          <p className="muted small hidden-note">
            {hidden_count === 1 ? '1 more scholar, not named' : `${hidden_count} more scholars, not named`} at the family's request.
          </p>
        )}
        {pending > 0 && done.length > 0 && (
          <p className="muted small">{pending} still to be filled in by teachers.</p>
        )}
      </section>
    </article>
  )
}
