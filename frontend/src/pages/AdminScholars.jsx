import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api.js'
import { Async, Avatar, Empty, PageHead, Panel, useApi, useToast } from '../ui.jsx'

export default function AdminScholars() {
  const [params, setParams] = useSearchParams()
  const fund = params.get('fund') || ''
  const teacher = params.get('teacher') || ''
  const qs = new URLSearchParams()
  if (fund) qs.set('fund_id', fund)
  if (teacher) qs.set('teacher_id', teacher)
  const scholars = useApi(`/scholars?${qs}`)
  const funds = useApi('/funds')
  const teachers = useApi('/users?role=teacher')
  const [editing, setEditing] = useState(null) // null | 'new' | scholar

  const setFilter = (k, v) => {
    const p = new URLSearchParams(params)
    v ? p.set(k, v) : p.delete(k)
    setParams(p, { replace: true })
  }

  return (
    <>
      <PageHead title="Scholars" sub="Who each fund supports, their teacher, and what their parents agreed to.">
        <button className="btn btn-primary" onClick={() => setEditing('new')} disabled={!funds.data || !teachers.data}>Add a scholar</button>
      </PageHead>
      <div className="toolbar">
        <label className="inline-field"><span>Fund</span>
          <select value={fund} onChange={(e) => setFilter('fund', e.target.value)}>
            <option value="">All funds</option>
            {funds.data?.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
          </select>
        </label>
        <label className="inline-field"><span>Teacher</span>
          <select value={teacher} onChange={(e) => setFilter('teacher', e.target.value)}>
            <option value="">All teachers</option>
            {teachers.data?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
        </label>
      </div>
      <Async q={scholars}>
        {(list) => list.length === 0 ? (
          <Empty>{fund || teacher ? 'No scholars match these filters.' : 'No scholars yet. Add the first one.'}</Empty>
        ) : (
          <div className="table-scroll">
            <table className="ledger-table sticky-first">
              <thead>
                <tr>
                  <th scope="col">Scholar</th><th scope="col" className="hide-sm">Class</th><th scope="col">Fund</th><th scope="col" className="hide-sm">Teacher</th>
                  <th scope="col">Parents agreed to</th><th scope="col"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {list.map((s) => (
                  <tr key={s.id} className={s.is_active ? '' : 'archived'}>
                    <td>
                      <span className="name-cell">
                        <Avatar name={`${s.first_name} ${s.last_name}`} size="sm" />
                        {s.first_name} {s.last_name}
                        {!s.is_active && <span className="muted small"> (archived)</span>}
                      </span>
                    </td>
                    <td className="hide-sm">{s.class_name}</td>
                    <td>{s.fund_name}</td>
                    <td className="hide-sm">{s.teacher_name}</td>
                    <td className="small"><Consents s={s} /></td>
                    <td><button className="btn btn-quiet btn-sm" onClick={() => setEditing(s)} aria-label={`Edit ${s.first_name} ${s.last_name}`}>Edit</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Async>
      {editing && (
        <Panel title={editing === 'new' ? 'Add a scholar' : `Edit ${editing.first_name} ${editing.last_name}`} onClose={() => setEditing(null)}>
          <ScholarForm
            scholar={editing === 'new' ? null : editing}
            funds={funds.data || []}
            teachers={teachers.data || []}
            defaultFund={fund}
            onDone={() => { setEditing(null); scholars.reload() }}
          />
        </Panel>
      )}
    </>
  )
}

function Consents({ s }) {
  const yes = [s.consent_report && 'report', s.consent_public && 'public page', s.consent_photo && 'photos'].filter(Boolean)
  return yes.length ? yes.join(', ') : <span className="muted">nothing shared</span>
}

function ScholarForm({ scholar, funds, teachers, defaultFund, onDone }) {
  const toast = useToast()
  const [f, setF] = useState(scholar ? { ...scholar } : {
    first_name: '', last_name: '', class_name: 'Grade 6', joined_year: new Date().getFullYear(),
    fund_id: defaultFund || funds.find((x) => x.is_active)?.id || '', teacher_id: teachers.find((t) => t.is_active)?.id || '',
    consent_report: true, consent_public: false, consent_photo: false, is_active: true,
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  async function save(e) {
    e.preventDefault()
    if (!f.first_name.trim() || !f.last_name.trim()) { setError('Enter the first and last name.'); return }
    if (!f.fund_id || !f.teacher_id) { setError('Pick a fund and a teacher.'); return }
    setBusy(true)
    setError('')
    const body = {
      first_name: f.first_name.trim(), last_name: f.last_name.trim(), class_name: f.class_name,
      joined_year: Number(f.joined_year), fund_id: Number(f.fund_id), teacher_id: Number(f.teacher_id),
      consent_report: f.consent_report, consent_public: f.consent_public, consent_photo: f.consent_photo, is_active: f.is_active,
    }
    try {
      scholar ? await api.patch(`/scholars/${scholar.id}`, body) : await api.post('/scholars', body)
      toast(scholar ? 'Scholar saved' : 'Scholar added')
      onDone()
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <form onSubmit={save} noValidate className="stack">
      <div className="two-fields">
        <label className="field"><span>First name</span><input autoComplete="off" value={f.first_name} onChange={set('first_name')} /></label>
        <label className="field"><span>Last name</span><input autoComplete="off" value={f.last_name} onChange={set('last_name')} /></label>
      </div>
      <div className="two-fields">
        <label className="field"><span>Class</span>
          <select value={f.class_name} onChange={set('class_name')}>
            {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((g) => <option key={g}>Grade {g}</option>)}
          </select>
        </label>
        <label className="field"><span>Joined the fund in</span>
          <input type="number" inputMode="numeric" value={f.joined_year} onChange={set('joined_year')} /></label>
      </div>
      <label className="field"><span>Fund</span>
        <select value={f.fund_id} onChange={set('fund_id')}>
          <option value="">Pick a fund</option>
          {funds.filter((x) => x.is_active || x.id === f.fund_id).map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
        </select>
      </label>
      <label className="field"><span>Class teacher</span>
        <select value={f.teacher_id} onChange={set('teacher_id')}>
          <option value="">Pick a teacher</option>
          {teachers.filter((t) => t.is_active || t.id === f.teacher_id).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select>
      </label>
      <fieldset className="field consents">
        <legend>What the parents agreed to</legend>
        <label className="check"><input type="checkbox" checked={f.consent_report} onChange={set('consent_report')} />
          <span>Name them in the family's term report<span className="small muted">If not, the report says one more scholar is not named.</span></span></label>
        <label className="check"><input type="checkbox" checked={f.consent_public} onChange={set('consent_public')} />
          <span>Show their first name on the public page<span className="small muted">Only the first name and initials, nothing else.</span></span></label>
        <label className="check"><input type="checkbox" checked={f.consent_photo} onChange={set('consent_photo')} />
          <span>Teachers may add a photo to the term report<span className="small muted">Photos never appear on the public page.</span></span></label>
      </fieldset>
      {scholar && (
        <label className="check"><input type="checkbox" checked={f.is_active} onChange={set('is_active')} /> Still supported by the fund (untick to archive)</label>
      )}
      {error && <p className="field-error" role="alert">{error}</p>}
      <button className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : scholar ? 'Save scholar' : 'Add scholar'}</button>
    </form>
  )
}
