import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, download } from '../api.js'
import { Async, copyText, useApi, useToast } from '../ui.jsx'
import ReportView from './ReportView.jsx'

export default function AdminReport() {
  const { fundId, termId } = useParams()
  const q = useApi(`/reports/${fundId}/${termId}`)
  const toast = useToast()
  const [busy, setBusy] = useState(null)

  async function run(key, fn) {
    setBusy(key)
    try { await fn() } catch (err) { toast(err.message, 'error') } finally { setBusy(null) }
  }

  return (
    <>
      <p className="back-row">
        <Link to={`/admin/reports?term=${termId}`} className="back">Back to term reports</Link>
        <span className="small muted">This is what the family sees.</span>
      </p>
      <Async q={q}>
        {(data) => (
          <ReportView
            data={data}
            actions={
              <>
                <button className="btn btn-quiet" disabled={!!busy}
                  onClick={() => run('pdf', () => download(`/reports/${fundId}/${termId}/pdf`, 'term-report.pdf'))}>
                  {busy === 'pdf' ? 'Preparing PDF…' : 'Download PDF'}
                </button>
                {data.report ? (
                  <button className="btn btn-quiet" onClick={() => copyText(data.report.share_url, toast, 'Private link copied')}>Copy private link</button>
                ) : (
                  <button className="btn btn-quiet" disabled={!!busy}
                    onClick={() => run('gen', async () => { await api.post(`/reports/${fundId}/${termId}/generate`); toast('Report ready'); q.reload() })}>
                    {busy === 'gen' ? 'Generating…' : 'Generate private link'}
                  </button>
                )}
                <button className="btn btn-primary" disabled={!!busy}
                  onClick={() => run('send', async () => {
                    await api.post(`/reports/${fundId}/${termId}/send`, { channel: data.fund.preferred_channel })
                    toast('Recorded in outbox. Demo: not actually sent.')
                    q.reload()
                  })}>
                  {busy === 'send' ? 'Sending…' : `Send to family by ${data.fund.preferred_channel === 'whatsapp' ? 'WhatsApp' : 'email'}`}
                </button>
              </>
            }
          />
        )}
      </Async>
    </>
  )
}
