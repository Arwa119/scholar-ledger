import { Link } from 'react-router-dom'
import { Async, Meter, PageHead, useApi } from '../ui.jsx'
import { OutboxList } from './AdminOutbox.jsx'

export default function AdminHome() {
  const q = useApi('/admin/stats')
  return (
    <Async q={q}>
      {(s) => (
        <>
          <PageHead title={`${s.term.name} term`} sub={`Runs until ${new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long' }).format(new Date(s.term.end_date))}`}>
            <Link to="/admin/reports" className="btn btn-primary">Prepare term reports</Link>
          </PageHead>

          <section className="block">
            <h2 className="h3">Progress from teachers</h2>
            <Meter done={s.entries_done} total={s.entries_expected} label="scholars have this term's progress" />
            {s.pending_by_teacher.filter((t) => t.pending > 0).length === 0 ? (
              <p className="muted">Every teacher has finished this term.</p>
            ) : (
              <table className="ledger-table">
                <caption className="sr-only">Scholars still waiting, by teacher</caption>
                <thead><tr><th scope="col">Teacher</th><th scope="col" className="num">Still to fill in</th></tr></thead>
                <tbody>
                  {s.pending_by_teacher.filter((t) => t.pending > 0).map((t) => (
                    <tr key={t.teacher_id}><td>{t.teacher_name}</td><td className="num">{t.pending}</td></tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>

          <dl className="figures">
            <div><dt>Funds</dt><dd>{s.funds}</dd></div>
            <div><dt>Scholars</dt><dd>{s.scholars}</dd></div>
            <div><dt>Teachers</dt><dd>{s.teachers}</dd></div>
            <div><dt>Donor families</dt><dd>{s.sponsors}</dd></div>
            <div><dt>Reports sent this term</dt><dd className="teal">{s.reports_sent_this_term}</dd></div>
          </dl>

          <section className="block">
            <div className="block-head">
              <h2 className="h3">Recently sent</h2>
              <Link to="/admin/outbox">See the full outbox</Link>
            </div>
            {s.recent_outbox.length === 0
              ? <p className="muted">Nothing sent yet. Reports you send from Term reports will show here.</p>
              : <OutboxList items={s.recent_outbox} compact />}
          </section>

          <section className="block quick">
            <h2 className="h3">Other things you can do</h2>
            <ul className="link-list">
              <li><Link to="/admin/scholars">Add or edit a scholar</Link></li>
              <li><Link to="/admin/people">Invite a teacher or family</Link></li>
              <li><Link to="/admin/funds">Set up a new fund</Link></li>
              <li><Link to="/admin/export">Export figures for the annual report</Link></li>
            </ul>
          </section>
        </>
      )}
    </Async>
  )
}
