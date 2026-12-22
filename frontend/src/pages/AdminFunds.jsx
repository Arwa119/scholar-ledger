import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import { Async, Empty, PageHead, Panel, useApi, useToast } from '../ui.jsx'

const BLANK = {
  name: '', family_name: '', description: '', criteria: '', established_year: new Date().getFullYear(),
  contact_email: '', contact_phone: '', preferred_channel: 'email', is_active: true,
}

export function FundForm({ fund, onDone }) {
  const toast = useToast()
  const [f, setF] = useState(() => {
    if (!fund) return BLANK
    const out = { ...BLANK }
    for (const k in BLANK) if (fund[k] !== null && fund[k] !== undefined) out[k] = fund[k]
    return out
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  async function save(e) {
    e.preventDefault()
    if (!f.name.trim() || !f.family_name.trim()) { setError('Enter the fund name and the family name.'); return }
    const year = Number(f.established_year)
    if (!Number.isInteger(year) || year < 1900 || year > 2100) { setError('Enter the year the fund started, for example 2019.'); return }
    setBusy(true)
    setError('')
    const body = {
      name: f.name.trim(), family_name: f.family_name.trim(), description: f.description.trim(), criteria: f.criteria.trim(),
      established_year: year, contact_email: f.contact_email.trim(), contact_phone: f.contact_phone.trim(),
      preferred_channel: f.preferred_channel, is_active: f.is_active,
    }
    try {
      const saved = fund ? await api.patch(`/funds/${fund.id}`, body) : await api.post('/funds', body)
      toast(fund ? 'Fund saved' : 'Fund added')
      onDone(saved)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <form onSubmit={save} noValidate className="stack">
      <label className="field"><span>Fund name</span>
        <input name="fund-name" autoComplete="off" value={f.name} onChange={set('name')} placeholder="Rahat Ara Memorial Fund…" /></label>
      <label className="field"><span>Family name</span>
        <input name="family-name" autoComplete="off" value={f.family_name} onChange={set('family_name')} placeholder="Qureshi…" /></label>
      <label className="field"><span>About the fund</span>
        <textarea rows="3" maxLength={400} value={f.description} onChange={set('description')} />
        <span className="counter">{f.description.length} of 400</span></label>
      <label className="field"><span>Who it supports</span>
        <textarea rows="2" maxLength={400} value={f.criteria} onChange={set('criteria')} placeholder="Girls in Grades 6 to 10 whose families…" />
        <span className="counter">{f.criteria.length} of 400</span></label>
      <label className="field"><span>Year started</span>
        <input type="number" inputMode="numeric" value={f.established_year} onChange={set('established_year')} /></label>
      <label className="field"><span>Family email</span>
        <input type="email" autoComplete="off" spellCheck={false} value={f.contact_email} onChange={set('contact_email')} placeholder="family@example.pk…" /></label>
      <label className="field"><span>Family phone (WhatsApp)</span>
        <input type="tel" autoComplete="off" value={f.contact_phone} onChange={set('contact_phone')} placeholder="0300-0000000…" /></label>
      <fieldset className="field"><legend>Send reports by</legend>
        <div className="radio-row">
          <label className="check"><input type="radio" name="channel" checked={f.preferred_channel === 'email'} onChange={() => setF({ ...f, preferred_channel: 'email' })} /> Email</label>
          <label className="check"><input type="radio" name="channel" checked={f.preferred_channel === 'whatsapp'} onChange={() => setF({ ...f, preferred_channel: 'whatsapp' })} /> WhatsApp</label>
        </div>
      </fieldset>
      {fund && (
        <label className="check"><input type="checkbox" checked={f.is_active} onChange={set('is_active')} /> Fund is active (untick to archive it)</label>
      )}
      {error && <p className="field-error" role="alert">{error}</p>}
      <button className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : fund ? 'Save fund' : 'Add fund'}</button>
    </form>
  )
}

export default function AdminFunds() {
  const q = useApi('/funds')
  const [adding, setAdding] = useState(false)
  return (
    <>
      <PageHead title="Funds" sub="Each named fund, the family behind it and how they like to hear from the school.">
        <button className="btn btn-primary" onClick={() => setAdding(true)}>Add a fund</button>
      </PageHead>
      <Async q={q}>
        {(funds) => funds.length === 0 ? <Empty>No funds yet. Add the first one to start.</Empty> : (
          <div className="table-scroll">
            <table className="ledger-table">
              <thead>
                <tr><th scope="col">Fund</th><th scope="col">Family</th><th scope="col" className="num">Scholars</th><th scope="col" className="num">Family accounts</th><th scope="col">Sends by</th><th scope="col">Status</th></tr>
              </thead>
              <tbody>
                {funds.map((f) => (
                  <tr key={f.id}>
                    <td><Link to={`/admin/funds/${f.id}`} className="serif-link">{f.name}</Link></td>
                    <td>{f.family_name}</td>
                    <td className="num">{f.scholar_count}</td>
                    <td className="num">{f.sponsor_count}</td>
                    <td>{f.preferred_channel === 'whatsapp' ? 'WhatsApp' : 'Email'}</td>
                    <td>{f.is_active ? 'Active' : <span className="muted">Archived</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Async>
      {adding && (
        <Panel title="Add a fund" onClose={() => setAdding(false)}>
          <FundForm onDone={() => { setAdding(false); q.reload() }} />
        </Panel>
      )}
    </>
  )
}
