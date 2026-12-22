import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, download } from '../api.js'
import { Async, Empty, PageHead, TermPicker, fmtDate, fmtDateTime, useApi, useToast } from '../ui.jsx'

export default function AdminReports() {
  const terms = useApi('/terms')
  const [params, setParams] = useSearchParams()
  return (
    <>
      <PageHead title="Term reports" sub="One report per fund, per term. Generate it, check it, then send it to the family." />
      <Async q={terms}>
        {(list) => {
          if (list.length === 0) return <Empty>Add a term first on the Terms page.</Empty>
          const id = Number(params.get('term')) || (list.find((t) => t.is_current) || list[0]).id
          return (
            <>
              <div className="toolbar">
                <TermPicker terms={list} value={id} onChange={(v) => setParams({ term: v })} />
              </div>
              <ReportRows termId={id} />
            </>
          )
        }}
      </Async>
    </>
  )
}

function ReportRows({ termId }) {
  const q = useApi(`/reports?term_id=${termId}`)
  const toast = useToast()
  const [busy, setBusy] = useState(null)

  async function run(key, fn) {
    setBusy(key)
    try { await fn() } catch (err) { toast(err.message, 'error') } finally { setBusy(null) }
  }

  const generate = (r) => run(`g${r.fund_id}`, async () => {
    await api.post(`/reports/${r.fund_id}/${termId}/generate`)
    toast(`Report ready for ${r.fund_name}`)
    q.reload()
  })
  const send = (r, channel) => run(`${channel}${r.fund_id}`, async () => {
    await api.post(`/reports/${r.fund_id}/${termId}/send`, { channel })
    toast('Recorded in outbox. Demo: not actually sent.')
    q.reload()
  })
  const pdf = (r) => run(`p${r.fund_id}`, () => download(`/reports/${r.fund_id}/${termId}/pdf`, 'term-report.pdf'))

  return (
    <Async q={q}>
      {(rows) => rows.length === 0 ? <Empty>No active funds. Add one on the Funds page.</Empty> : (
        <ul className="ledger report-rows">
          {rows.map((r) => {
            const b = (k) => busy === `${k}${r.fund_id}`
            const left = r.scholars - r.entries_done
            return (
              <li key={r.fund_id} className="rr">
                <div className="rr-main">
                  <h2 className="rr-name">{r.fund_name}</h2>
                  <p className="small">
                    <span className={r.entries_done < r.scholars ? 'warn-text' : 'teal'}>{r.entries_done} of {r.scholars}</span> {r.scholars === 1 ? 'scholar has' : 'scholars have'} progress
                  </p>
                  <p className="small muted">
                    {r.report ? `Generated ${fmtDate(r.report.generated_at)}` : 'Not generated yet'}
                    {r.last_sent && `. Last sent by ${r.last_sent.channel === 'whatsapp' ? 'WhatsApp' : 'email'} on ${fmtDateTime(r.last_sent.sent_at)}`}
                  </p>
                </div>
                <div className="rr-actions">
                  {left > 0 && (
                    <p className="small warn-text rr-note">
                      {left} {left === 1 ? 'scholar is' : 'scholars are'} still pending. Send now and the family sees them as not yet recorded.
                    </p>
                  )}
                  <Link className="btn btn-quiet" to={`/admin/reports/${r.fund_id}/${termId}`}>Preview</Link>
                  <button className="btn btn-quiet" onClick={() => generate(r)} disabled={!!busy}>
                    {b('g') ? 'Generating…' : r.report ? 'Regenerate' : 'Generate'}
                  </button>
                  <button className="btn btn-quiet" onClick={() => pdf(r)} disabled={!!busy}>{b('p') ? 'Preparing…' : 'PDF'}</button>
                  <button className="btn btn-primary" onClick={() => send(r, 'email')} disabled={!!busy}>
                    {b('email') ? 'Sending…' : 'Send by email'}
                  </button>
                  <button className="btn btn-primary" onClick={() => send(r, 'whatsapp')} disabled={!!busy}>
                    {b('whatsapp') ? 'Sending…' : 'Send by WhatsApp'}
                  </button>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </Async>
  )
}
