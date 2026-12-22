import { useState } from 'react'
import { download } from '../api.js'
import { Async, TermPicker, copyText, useApi, useAuth, useToast } from '../ui.jsx'
import ReportView from './ReportView.jsx'

export default function SponsorHome() {
  const { user } = useAuth()
  const terms = useApi('/terms')
  const [termId, setTermId] = useState(null)
  return (
    <Async q={terms}>
      {(list) => {
        if (!user.fund_id) return <p>Your account is not linked to a fund yet. Ask the school office to link it.</p>
        if (list.length === 0) return <p className="muted">No terms have been set up yet.</p>
        const id = termId ?? (list.find((t) => t.is_current) || list[0]).id
        return (
          <>
            <p className="page-sub greeting">Assalam o Alaikum, {user.name}. Here is how the scholars your fund supports are doing.</p>
            <div className="toolbar">
              <TermPicker terms={list} value={id} onChange={setTermId} />
            </div>
            <FundReport fundId={user.fund_id} termId={id} />
          </>
        )
      }}
    </Async>
  )
}

function FundReport({ fundId, termId }) {
  const q = useApi(`/reports/${fundId}/${termId}`)
  const toast = useToast()
  const [busy, setBusy] = useState(false)

  async function pdf() {
    setBusy(true)
    try { await download(`/reports/${fundId}/${termId}/pdf`, 'term-report.pdf') }
    catch (err) { toast(err.message, 'error') }
    finally { setBusy(false) }
  }

  return (
    <Async q={q}>
      {(data) => (
        <ReportView
          data={data}
          actions={
            <>
              <button className="btn btn-primary" onClick={pdf} disabled={busy}>{busy ? 'Preparing PDF…' : 'Download PDF'}</button>
              {data.report?.share_url
                ? <button className="btn btn-quiet" onClick={() => copyText(data.report.share_url, toast, 'Private link copied')}>Copy private link</button>
                : <span className="small muted">The school office has not prepared this term's report yet, so there is no private link.</span>}
            </>
          }
        />
      )}
    </Async>
  )
}
