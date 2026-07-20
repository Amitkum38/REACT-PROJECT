const SESSION_KEY = 'ddg_session'

const _apiUrl = import.meta.env.VITE_API_URL
// Dev: '' → Vite proxies /api to local Python
// Prod: '' → same-origin Netlify Functions (live auth)
// Optional override: VITE_API_URL=https://your-python-api
const API_BASE =
  import.meta.env.DEV
    ? ''
    : (_apiUrl === undefined || _apiUrl === null || _apiUrl === '')
      ? ''
      : _apiUrl

function readSession() {
  try {
    const raw = localStorage.getItem(SESSION_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

function writeSession(session) {
  if (session) localStorage.setItem(SESSION_KEY, JSON.stringify(session))
  else localStorage.removeItem(SESSION_KEY)
}

function authHeaders() {
  const session = readSession()
  const headers = { 'Content-Type': 'application/json' }
  if (session?.token) headers.Authorization = `Bearer ${session.token}`
  return headers
}

async function parseError(res, fallback) {
  try {
    const body = await res.json()
    if (typeof body.detail === 'string') return body.detail
    if (Array.isArray(body.detail)) {
      return body.detail.map((d) => d.msg || JSON.stringify(d)).join(', ')
    }
    return body.error || fallback
  } catch {
    return fallback
  }
}

export function fetchSession() {
  return readSession()
}

export async function loginMaster(userId, password) {
  return loginAny(userId, password, 'master')
}

export async function loginUser(userId, password) {
  return loginAny(userId, password, 'user')
}

async function loginAny(userId, password, expectedRole) {
  try {
    const res = await fetch(`${API_BASE}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ userId, password }),
    })
    if (!res.ok) {
      return { ok: false, error: await parseError(res, 'Invalid user ID or password.') }
    }
    const data = await res.json()
    const session = data.session
    if (!session || session.role !== expectedRole) {
      return {
        ok: false,
        error: expectedRole === 'master'
          ? 'Invalid master ID or password.'
          : 'Invalid user ID or password.',
      }
    }
    writeSession(session)
    return { ok: true, session }
  } catch {
    return {
      ok: false,
      error: 'Cannot reach auth server. Please try again in a moment.',
    }
  }
}

export async function logout() {
  try {
    await fetch(`${API_BASE}/api/auth/logout`, {
      method: 'POST',
      headers: authHeaders(),
    })
  } catch {
    // ignore network errors on logout
  } finally {
    writeSession(null)
  }
}

export async function fetchUsers() {
  const res = await fetch(`${API_BASE}/api/users`, { headers: authHeaders() })
  if (!res.ok) {
    throw new Error(await parseError(res, 'Failed to load users.'))
  }
  const data = await res.json()
  return Array.isArray(data.users) ? data.users : []
}

export async function createUser({ userId, password, name = '' }) {
  try {
    const res = await fetch(`${API_BASE}/api/users`, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ userId, password, name }),
    })
    if (!res.ok) {
      return { ok: false, error: await parseError(res, 'Could not create user.') }
    }
    return { ok: true }
  } catch {
    return { ok: false, error: 'Cannot reach auth server.' }
  }
}

export async function updateUser({ userId, password = '', name = '' }) {
  try {
    const res = await fetch(`${API_BASE}/api/users/${encodeURIComponent(userId)}`, {
      method: 'PATCH',
      headers: authHeaders(),
      body: JSON.stringify({ password, name }),
    })
    if (!res.ok) {
      return { ok: false, error: await parseError(res, 'Could not update user.') }
    }
    return { ok: true }
  } catch {
    return { ok: false, error: 'Cannot reach auth server.' }
  }
}

export async function deleteUser(userId) {
  try {
    const res = await fetch(`${API_BASE}/api/users/${encodeURIComponent(userId)}`, {
      method: 'DELETE',
      headers: authHeaders(),
    })
    if (!res.ok) {
      return { ok: false, error: await parseError(res, 'Could not delete user.') }
    }
    return { ok: true }
  } catch {
    return { ok: false, error: 'Cannot reach auth server.' }
  }
}
