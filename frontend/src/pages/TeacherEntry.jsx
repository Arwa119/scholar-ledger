import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api.js'
import { Async, AuthImg, Avatar, useApi, useToast } from '../ui.jsx'

export default function TeacherEntry() {
  const { scholarId } = useParams()
  const q = useApi('/teacher/roster')
  return (
    <Async q={q}>
      {(roster) => {
        const row = roster.scholars.find((r) => String(r.scholar.id) === scholarId)
        if (!row) return <p>This scholar is not on your list. <Link to="/teacher">Back to my scholars</Link></p>
        return <EntryForm key={scholarId} roster={roster} row={row} />
      }}
    </Async>
  )
}

const GRADES = [
  ['A', 'Excellent'],
  ['B', 'Good'],
  ['C', 'Steady'],
  ['D', 'Needs help'],
  ['E', 'Struggling'],
]

function EntryForm({ roster, row }) {
  const { scholar: s, entry } = row
  const navigate = useNavigate()
  const toast = useToast()
  const [f, setF] = useState({
    attendance_pct: entry?.attendance_pct ?? 90,
    grade_band: entry?.grade_band ?? '',
    achievement: entry?.achievement ?? '',
    note: entry?.note ?? '',
  })
  const [file, setFile] = useState(null)
  const [photo, setPhoto] = useState({ has: entry?.has_photo, url: entry?.photo_url })
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(false)
  const [dirty, setDirty] = useState(false)

  useEffect(() => {
    if (!dirty) return
    const warn = (e) => { e.preventDefault(); e.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  const set = (k, v) => { setF((x) => ({ ...x, [k]: v })); setDirty(true) }

  function validate() {
    const e = {}
    const a = Number(f.attendance_pct)
    if (!Number.isInteger(a) || a < 0 || a > 100) e.attendance_pct = 'Attendance must be a whole number from 0 to 100.'
    if (!f.grade_band) e.grade_band = 'Pick a grade band.'
    if (!f.achievement.trim()) e.achievement = 'Write one thing this scholar did well this term.'
    if (f.achievement.length > 140) e.achievement = 'Keep the achievement to 140 characters.'
    if (f.note.length > 280) e.note = 'Keep the note to 280 characters.'
    if (file && !/^image\/(jpeg|png)$/.test(file.type)) e.photo = 'Choose a JPEG or PNG photo.'
    else if (file && file.size > 2 * 1024 * 1024) e.photo = 'That photo is over 2 MB. Choose a smaller one.'
    return e
  }

  async function save(ev) {
    ev.preventDefault()
    const e = validate()
    setErrors(e)
    if (Object.keys(e).length) {
      document.getElementById(`f-${Object.keys(e)[0]}`)?.focus()
      return
    }
    setBusy(true)
    try {
      const saved = await api.put('/progress', {
        scholar_id: s.id,
        term_id: roster.term.id,
        attendance_pct: Number(f.attendance_pct),
        grade_band: f.grade_band,
        achievement: f.achievement.trim(),
        note: f.note.trim(),
      })
      if (file) {
        const form = new FormData()
        form.append('file', file)
        try {
          await api.upload(`/progress/${saved.id}/photo`, form)
        } catch (err) {
          toast(`Progress saved, but the photo was not: ${err.message}`, 'error')
        }
      }
      setDirty(false)
      const next = roster.scholars.find((r) => !r.entry && r.scholar.id !== s.id)
      navigate('/teacher', {
        state: { saved: s.first_name, nextId: next?.scholar.id, nextName: next && `${next.scholar.first_name} ${next.scholar.last_name}` },
      })
    } catch (err) {
      toast(err.message, 'error')
      setBusy(false)
    }
  }

  async function removePhoto() {
    try {
      await api.del(`/progress/${entry.id}/photo`)
      setPhoto({ has: false, url: null })
      toast('Photo removed')
    } catch (err) {
      toast(err.message, 'error')
    }
  }

  return (
    <form className="entry" onSubmit={save} noValidate>
      <Link to="/teacher" className="back">Back to my scholars</Link>
      <div className="entry-head">
        <Avatar name={`${s.first_name} ${s.last_name}`} size="lg" />
        <div>
          <h1>{s.first_name} {s.last_name}</h1>
          <p className="muted">{s.class_name}, {roster.term.name} term</p>
        </div>
      </div>

      <fieldset className="field">
        <legend>Attendance this term</legend>
        <div className="attendance">
          <input
            id="f-attendance_pct" type="number" inputMode="numeric" min="0" max="100" step="1"
            aria-label="Attendance percent" value={f.attendance_pct}
            onChange={(e) => set('attendance_pct', e.target.value === '' ? '' : Number(e.target.value))}
            aria-invalid={!!errors.attendance_pct}
          />
          <span className="pct-sign" aria-hidden="true">%</span>
          <input
            type="range" min="0" max="100" step="1" aria-label="Attendance slider"
            value={Number(f.attendance_pct) || 0} onChange={(e) => set('attendance_pct', Number(e.target.value))}
          />
        </div>
        {errors.attendance_pct && <p className="field-error">{errors.attendance_pct}</p>}
      </fieldset>

      <fieldset className="field">
        <legend>Grade band</legend>
        <div className="segmented" role="radiogroup" aria-label="Grade band">
          {GRADES.map(([g, label], i) => (
            <label key={g} className={`seg ${f.grade_band === g ? 'on' : ''}`}>
              <input
                type="radio" name="grade_band" value={g} id={i === 0 ? 'f-grade_band' : undefined}
                checked={f.grade_band === g} onChange={() => set('grade_band', g)}
              />
              <strong>{g}</strong>
              <span className="small">{label}</span>
            </label>
          ))}
        </div>
        {errors.grade_band && <p className="field-error">{errors.grade_band}</p>}
      </fieldset>

      <label className="field">
        <span>One thing they did well</span>
        <textarea
          id="f-achievement" rows="2" maxLength={140} value={f.achievement} autoComplete="off"
          onChange={(e) => set('achievement', e.target.value)} placeholder="Won the class spelling bee…"
          aria-invalid={!!errors.achievement} aria-describedby="ach-count"
        />
        <span id="ach-count" className={`counter ${f.achievement.length > 125 ? 'near' : ''}`}>{f.achievement.length} of 140</span>
        {errors.achievement && <p className="field-error">{errors.achievement}</p>}
      </label>

      <label className="field">
        <span>Note for the family <span className="muted">(optional)</span></span>
        <textarea
          id="f-note" rows="3" maxLength={280} value={f.note} autoComplete="off"
          onChange={(e) => set('note', e.target.value)} placeholder="Reads aloud more confidently since September…"
          aria-describedby="note-count"
        />
        <span id="note-count" className={`counter ${f.note.length > 260 ? 'near' : ''}`}>{f.note.length} of 280</span>
        {errors.note && <p className="field-error">{errors.note}</p>}
      </label>

      {s.consent_photo ? (
        <div className="field">
          <span className="label">Photo <span className="muted">(optional, parents agreed)</span></span>
          {photo.has && photo.url && !file && (
            <div className="photo-current">
              <AuthImg src={photo.url} alt={`Current photo for ${s.first_name}`} width="96" height="96" className="sl-photo" />
              <button type="button" className="btn btn-quiet" onClick={removePhoto}>Remove photo</button>
            </div>
          )}
          <input
            id="f-photo" type="file" accept="image/jpeg,image/png" aria-label="Choose a photo"
            onChange={(e) => { setFile(e.target.files[0] || null); setDirty(true) }}
          />
          <span className="small muted">JPEG or PNG, up to 2 MB.</span>
          {errors.photo && <p className="field-error">{errors.photo}</p>}
        </div>
      ) : (
        <p className="small muted">No photo for {s.first_name}. The parents have not agreed to photos.</p>
      )}

      <div className="entry-actions">
        <button className="btn btn-primary btn-big" disabled={busy}>{busy ? 'Saving…' : 'Save progress'}</button>
        <Link to="/teacher" className="btn btn-quiet btn-big">Cancel</Link>
      </div>
    </form>
  )
}
