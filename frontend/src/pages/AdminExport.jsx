import { useState } from 'react'
import { download } from '../api.js'
import { Async, PageHead, TermPicker, useApi, useToast } from '../ui.jsx'

export default function AdminExport() {
  const terms = useApi('/terms')
  const toast = useToast()
  const [termId, setTermId] = useState(null)
  const [busy, setBusy] = useState(false)

  async function go() {
    setBusy(true)
    try {
      await download(termId ? `/export/csv?term_id=${termId}` : '/export/csv', 'scholarships.csv')
      toast('CSV downloaded')
    } catch (err) {
      toast(err.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHead title="Annual report export" sub="The figures for the scholarship section of the trust's annual report, as a spreadsheet." />
      <Async q={terms}>
        {(list) => (
          <div className="block export">
            <div className="toolbar">
              <TermPicker terms={list} value={termId} onChange={setTermId} allowAll />
              <button className="btn btn-primary" onClick={go} disabled={busy}>{busy ? 'Preparing…' : 'Download CSV'}</button>
            </div>
            <h2 className="h3">How to use it</h2>
            <p>
              Open the file in Excel or Google Sheets. There is one row per scholar per term, with the fund, the family,
              attendance, grade band and the achievement the teacher wrote.
            </p>
            <p>
              Names follow the parents' wishes. Scholars whose parents agreed to public listing show as a first name and
              initial, for example &ldquo;Ayesha K.&rdquo;. Everyone else shows as &ldquo;Name withheld&rdquo;, so the file is safe to paste into a
              printed report.
            </p>
            <p className="small muted">Columns: fund, family, term, scholar, class, attendance_pct, grade_band, achievement.</p>
          </div>
        )}
      </Async>
    </>
  )
}
