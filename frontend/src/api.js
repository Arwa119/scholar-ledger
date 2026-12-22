// One fetch wrapper: adds the token, turns {detail} into a readable Error.
const KEY = 'sl_token'

export function getToken() {
  try { return localStorage.getItem(KEY) } catch { return null }
}
export function setToken(t) {
  try { t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY) } catch { /* private mode: session-only */ }
}

function message(detail, status) {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) {
    const d = detail[0]
    const field = d.loc?.[d.loc.length - 1]
    return field ? `Check ${String(field).replace(/_/g, ' ')}: ${d.msg}` : d.msg
  }
  if (status >= 500) return 'The server hit a problem. Try again in a moment.'
  return 'Something went wrong. Try again.'
}

async function request(path, { method = 'GET', body, form, raw } = {}) {
  const headers = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  let payload
  if (form) payload = form
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }
  let res
  try {
    res = await fetch(`/api${path}`, { method, headers, body: payload })
  } catch {
    throw new Error('Could not reach the server. Check that the backend is running.')
  }
  if (res.status === 401 && token && !path.startsWith('/auth/')) {
    setToken(null)
    window.dispatchEvent(new Event('sl-signed-out'))
  }
  if (!res.ok) {
    let detail
    try { detail = (await res.json()).detail } catch { /* non-JSON error */ }
    const err = new Error(message(detail, res.status))
    err.status = res.status
    throw err
  }
  if (raw) return res
  if (res.status === 204) return null
  return res.json()
}

export const api = {
  get: (p) => request(p),
  post: (p, body) => request(p, { method: 'POST', body }),
  put: (p, body) => request(p, { method: 'PUT', body }),
  patch: (p, body) => request(p, { method: 'PATCH', body }),
  del: (p) => request(p, { method: 'DELETE' }),
  upload: (p, form) => request(p, { method: 'POST', form }),
  blob: (p) => request(p, { raw: true }).then((r) => r.blob()),
}

// Download an authenticated file (PDF, CSV) by fetching it with the token.
export async function download(path, filename) {
  const res = await request(path, { raw: true })
  const cd = res.headers.get('Content-Disposition') || ''
  const name = cd.match(/filename="?([^";]+)"?/)?.[1] || filename
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = name
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
