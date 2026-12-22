import { useState } from 'react'
import { api } from '../api.js'
import { Async, Empty, PageHead, fmtDate, useApi, useToast } from '../ui.jsx'

export default function AdminTerms() {
  const q = useApi('/terms')
  const toast = useToast()
  const [f, setF] = useState({ name: '', start_date: '', end_date: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(null)

  async function add(e) {
    e.preventDefault()
    if (!f.name.trim() || !f.start_date || !f.end_date) { setError('Enter a name, a start date and an end date.'); return }
    if (f.end_date <= f.start_date) { setError('The end date must come after the start date.'); return }
    setBusy('add')
    setError('')
    try {
      await api.post('/terms', { ...f, name: f.name.trim() })
      toast(`${f.name.trim()} added`)
      setF({ name: '', start_date: '', end_date: '' })
      q.reload()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(null)
    }
  }

  async function makeCurrent(t) {
    if (!window.confirm(`Make ${t.name} the current term? Teachers will start entering progress for ${t.name}.`)) return
    setBusy(t.id)
    try {
      await api.post(`/terms/${t.id}/make-current`)
      toast(`${t.name} is now the current term`)
      q.reload()
    } catch (err) {
      toast(err.message, 'error')
    } finally {
      setBusy(null)
    }
  }

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  return (
    <>
      <PageHead title="Terms" sub="Teachers can only fill in progress for the current term." />
      <Async q={q}>
        {(terms) => terms.length === 0 ? <Empty>No terms yet. Add the first one below.</Empty> : (
          <table className="ledger-table">
            <thead><tr><th scope="col">Term</th><th scope="col">Dates</th><th scope="col"><span className="sr-only">Status</span></th></tr></thead>
            <tbody>
              {terms.map((t) => (
                <tr key={t.id}>
                  <td className="serif-cell">{t.name}</td>
                  <td>{fmtDate(t.start_date)} to {fmtDate(t.end_date)}</td>
                  <td>
                    {t.is_current
                      ? <span className="status status-done">Current term</span>
                      : <button className="btn btn-quiet btn-sm" onClick={() => makeCurrent(t)} disabled={!!busy}>{busy === t.id ? 'Switching…' : 'Make current'}</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Async>

      <section className="block">
        <h2 className="h3">Add a term</h2>
        <form onSubmit={add} noValidate className="term-form">
          <label className="field"><span>Name</span>
            <input autoComplete="off" value={f.name} onChange={set('name')} placeholder="Spring 2027…" /></label>
          <label className="field"><span>Starts</span>
            <input type="date" value={f.start_date} onChange={set('start_date')} /></label>
          <label className="field"><span>Ends</span>
            <input type="date" value={f.end_date} onChange={set('end_date')} /></label>
          <button className="btn btn-primary" disabled={!!busy}>{busy === 'add' ? 'Adding…' : 'Add term'}</button>
        </form>
        {error && <p className="field-error" role="alert">{error}</p>}
      </section>
    </>
  )
}
