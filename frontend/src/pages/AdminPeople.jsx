import { useState } from 'react'
import { api } from '../api.js'
import { Async, PageHead, copyText, fmtDate, useApi, useAuth, useToast } from '../ui.jsx'

const ROLE = { admin: 'School office', teacher: 'Teacher', sponsor: 'Donor family' }

export default function AdminPeople() {
  const users = useApi('/users')
  const invites = useApi('/invites')
  const funds = useApi('/funds')
  const { user: me } = useAuth()
  const toast = useToast()
  const [busy, setBusy] = useState(null)
  const [role, setRole] = useState('teacher')
  const [fundId, setFundId] = useState('')

  async function run(key, fn) {
    setBusy(key)
    try { await fn() } catch (err) { toast(err.message, 'error') } finally { setBusy(null) }
  }

  const toggle = (u) => run(`u${u.id}`, async () => {
    await api.patch(`/users/${u.id}`, { is_active: !u.is_active })
    toast(u.is_active ? `${u.name} archived. They can no longer sign in.` : `${u.name} can sign in again`)
    users.reload()
  })

  const create = (e) => {
    e.preventDefault()
    if (role === 'sponsor' && !fundId) { toast('Pick the fund this family supports.', 'error'); return }
    run('create', async () => {
      const inv = await api.post('/invites', role === 'sponsor' ? { role, fund_id: Number(fundId) } : { role })
      toast(`Invite ${inv.code} created`)
      invites.reload()
    })
  }

  const remove = (inv) => {
    if (!window.confirm(`Delete invite ${inv.code}? Anyone holding it will not be able to sign up.`)) return
    run(`d${inv.id}`, async () => { await api.del(`/invites/${inv.id}`); toast('Invite deleted'); invites.reload() })
  }

  const signupLink = (code) => `${window.location.origin}/signup?code=${encodeURIComponent(code)}`

  return (
    <>
      <PageHead title="People and invites" sub="Everyone who can sign in, and the codes that let new people join." />

      <section className="block">
        <h2 className="h3">Invite someone</h2>
        <form className="toolbar" onSubmit={create}>
          <label className="inline-field"><span>Joining as</span>
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              <option value="teacher">Teacher</option>
              <option value="sponsor">Donor family</option>
              <option value="admin">School office</option>
            </select>
          </label>
          {role === 'sponsor' && (
            <label className="inline-field"><span>For fund</span>
              <select value={fundId} onChange={(e) => setFundId(e.target.value)}>
                <option value="">Pick a fund</option>
                {funds.data?.filter((f) => f.is_active).map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
              </select>
            </label>
          )}
          <button className="btn btn-primary" disabled={!!busy}>{busy === 'create' ? 'Creating…' : 'Create invite code'}</button>
        </form>

        <Async q={invites}>
          {(list) => list.length === 0 ? <p className="muted">No invite codes yet.</p> : (
            <div className="table-scroll">
              <table className="ledger-table">
                <thead><tr><th scope="col">Code</th><th scope="col">For</th><th scope="col">Status</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead>
                <tbody>
                  {list.map((i) => (
                    <tr key={i.id}>
                      <td><span className="code" translate="no">{i.code}</span></td>
                      <td>{ROLE[i.role]}{i.fund_name && <span className="small muted"><br />{i.fund_name}</span>}</td>
                      <td>{i.used_at ? <span className="muted">Used by {i.used_by_name} on {fmtDate(i.used_at)}</span> : <span className="teal">Not used yet</span>}</td>
                      <td>
                        {!i.used_at && (
                          <span className="btn-group">
                            <button className="btn btn-quiet btn-sm" onClick={() => copyText(i.code, toast, 'Code copied')}>Copy code</button>
                            <button className="btn btn-quiet btn-sm" onClick={() => copyText(signupLink(i.code), toast, 'Sign-up link copied')}>Copy sign-up link</button>
                            <button className="btn btn-danger btn-sm" onClick={() => remove(i)} disabled={!!busy}>Delete</button>
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Async>
      </section>

      <section className="block">
        <h2 className="h3">People who can sign in</h2>
        <Async q={users}>
          {(list) => (
            <div className="table-scroll">
              <table className="ledger-table">
                <thead><tr><th scope="col">Name</th><th scope="col">Role</th><th scope="col">Email</th><th scope="col" className="hide-sm">Phone</th><th scope="col" className="hide-sm">Status</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead>
                <tbody>
                  {list.map((u) => (
                    <tr key={u.id} className={u.is_active ? '' : 'archived'}>
                      <td>{u.name}</td>
                      <td>{ROLE[u.role]}{u.fund_name && <span className="small muted"><br />{u.fund_name}</span>}</td>
                      <td>{u.email.split('@')[0]}<wbr />@{u.email.split('@')[1]}</td>
                      <td className="num hide-sm">{u.phone || <span className="muted">None</span>}</td>
                      <td className="hide-sm">{u.is_active ? 'Active' : <span className="muted">Archived</span>}</td>
                      <td>
                        {u.id !== me.id && (
                          <button className="btn btn-quiet btn-sm" onClick={() => toggle(u)} disabled={!!busy}>
                            {u.is_active ? 'Archive' : 'Restore'}
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Async>
      </section>
    </>
  )
}
