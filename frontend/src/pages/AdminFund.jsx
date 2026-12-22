import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api.js'
import { Async, Avatar, Panel, Plaque, fmtDate, fmtDateTime, useApi } from '../ui.jsx'
import { FundForm } from './AdminFunds.jsx'

export default function AdminFund() {
  const { id } = useParams()
  const fund = useApi(`/funds/${id}`)
  const scholars = useApi(`/scholars?fund_id=${id}`)
  const sponsors = useApi('/users?role=sponsor')
  const [editing, setEditing] = useState(false)

  return (
    <>
      <Link to="/admin/funds" className="back">Back to funds</Link>
      <Async q={fund}>
        {(f) => (
          <>
            <Plaque name={f.name} family={`The ${f.family_name} family, since ${f.established_year}`} as="h1" className="plaque-lg">
              {!f.is_active && <p className="warn-text">Archived. This fund is hidden from the public page and term reports.</p>}
              <p className="plaque-desc">{f.description || <span className="muted">No description yet.</span>}</p>
              <p className="plaque-criteria"><strong>Who it supports:</strong> {f.criteria || <span className="muted">Not written yet.</span>}</p>
              <div className="plaque-actions">
                <button className="btn btn-quiet" onClick={() => setEditing(true)}>Edit fund</button>
              </div>
            </Plaque>

            <div className="two-col">
              <section className="block">
                <h2 className="h3">Family contact</h2>
                <dl className="kv">
                  <dt>Email</dt><dd>{f.contact_email || <span className="muted">Not set</span>}</dd>
                  <dt>Phone</dt><dd>{f.contact_phone || <span className="muted">Not set</span>}</dd>
                  <dt>Sends by</dt><dd>{f.preferred_channel === 'whatsapp' ? 'WhatsApp' : 'Email'}</dd>
                </dl>
                <h3 className="h4">Family accounts</h3>
                <Async q={sponsors}>
                  {(users) => {
                    const mine = users.filter((u) => u.fund_id === f.id)
                    return mine.length === 0
                      ? <p className="muted small">No family account yet. Create a family invite on <Link to="/admin/people">People and invites</Link>.</p>
                      : <ul className="plain-list">{mine.map((u) => <li key={u.id}>{u.name}, {u.email}{!u.is_active && ' (archived)'}</li>)}</ul>
                  }}
                </Async>
              </section>
              <PastReports fundId={f.id} />
            </div>

            <section className="block">
              <div className="block-head">
                <h2 className="h3">Scholars in this fund</h2>
                <Link to={`/admin/scholars?fund=${f.id}`}>Manage scholars</Link>
              </div>
              <Async q={scholars}>
                {(list) => list.length === 0 ? <p className="muted">No scholars yet. Add them on the Scholars page.</p> : (
                  <ul className="ledger compact-rows">
                    {list.map((s) => (
                      <li key={s.id} className="mini-row">
                        <Avatar name={`${s.first_name} ${s.last_name}`} size="sm" />
                        <span className="grow">{s.first_name} {s.last_name}{!s.is_active && <span className="muted"> (archived)</span>}</span>
                        <span className="small muted">{s.class_name}, {s.teacher_name}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </Async>
            </section>

            {editing && (
              <Panel title="Edit fund" onClose={() => setEditing(false)}>
                <FundForm fund={f} onDone={() => { setEditing(false); fund.reload() }} />
              </Panel>
            )}
          </>
        )}
      </Async>
    </>
  )
}

function PastReports({ fundId }) {
  const [rows, setRows] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    let live = true
    api.get('/terms')
      .then((terms) => Promise.all(terms.map((t) =>
        api.get(`/reports?term_id=${t.id}`).then((rs) => ({ term: t, row: rs.find((r) => r.fund_id === fundId) })))))
      .then((r) => live && setRows(r), (e) => live && setError(e))
    return () => { live = false }
  }, [fundId])

  return (
    <section className="block">
      <h2 className="h3">Term reports</h2>
      {error && <p className="field-error">{error.message}</p>}
      {!rows && !error && <p className="muted">Loading…</p>}
      {rows && (
        <ul className="plain-list">
          {rows.map(({ term, row }) => (
            <li key={term.id}>
              <Link to={`/admin/reports/${fundId}/${term.id}`}>{term.name}</Link>
              <span className="small muted">
                {' '}{!row?.report ? 'not generated' : `generated ${fmtDate(row.report.generated_at)}`}
                {row?.last_sent && `, sent ${fmtDateTime(row.last_sent.sent_at)}`}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
