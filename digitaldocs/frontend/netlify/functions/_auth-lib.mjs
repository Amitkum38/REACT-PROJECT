import { connectLambda, getStore } from '@netlify/blobs'
import { createHash, randomBytes, scryptSync, timingSafeEqual } from 'node:crypto'

const MASTER_ID = process.env.DDG_MASTER_ID || 'Amit'
const MASTER_PASSWORD = process.env.DDG_MASTER_PASSWORD || 'Advik@#224'
const MASTER_NAME = process.env.DDG_MASTER_NAME || 'Amit'
const SESSION_MS = 1000 * 60 * 60 * 24 * 7

export function bindBlobs(event) {
  connectLambda(event)
}
export function json(status, body) {
  return {
    statusCode: status,
    headers: {
      'Content-Type': 'application/json',
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Headers': 'Content-Type, Authorization',
      'Access-Control-Allow-Methods': 'GET,POST,PATCH,DELETE,OPTIONS',
    },
    body: JSON.stringify(body),
  }
}

export function corsPreflight() {
  return json(204, {})
}

export function hashPassword(password) {
  const salt = randomBytes(16).toString('hex')
  const hash = scryptSync(password, salt, 32).toString('hex')
  return `${salt}$${hash}`
}

export function verifyPassword(password, stored) {
  try {
    const [salt, hash] = String(stored || '').split('$')
    if (!salt || !hash) return false
    const check = scryptSync(password, salt, 32)
    const expected = Buffer.from(hash, 'hex')
    if (check.length !== expected.length) return false
    return timingSafeEqual(check, expected)
  } catch {
    return false
  }
}

function usersStore() {
  return getStore('ddg-users')
}

function sessionsStore() {
  return getStore('ddg-sessions')
}

export async function ensureMaster() {
  const store = usersStore()
  const existing = await store.get(`user:${MASTER_ID}`, { type: 'json' })
  if (existing?.role === 'master' && existing.passwordHash) return existing

  const master = {
    userId: MASTER_ID,
    name: MASTER_NAME,
    role: 'master',
    passwordHash: hashPassword(MASTER_PASSWORD),
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
  }
  await store.setJSON(`user:${MASTER_ID}`, master)
  return master
}

export function matchBootstrapMaster(userId, password) {
  return (
    String(userId || '').trim() === MASTER_ID &&
    String(password || '') === MASTER_PASSWORD
  )
}

export function bootstrapMasterUser() {
  return {
    userId: MASTER_ID,
    name: MASTER_NAME,
    role: 'master',
    passwordHash: hashPassword(MASTER_PASSWORD),
  }
}

export async function getUser(userId) {
  if (!userId) return null
  return usersStore().get(`user:${userId}`, { type: 'json' })
}

export async function listRegularUsers() {
  const store = usersStore()

  const readOnce = async () => {
    const index = (await store.get('index:users', { type: 'json' })) || []
    const users = []
    const seen = new Set()

    for (const userId of index) {
      const user = await store.get(`user:${userId}`, { type: 'json' })
      if (user?.role === 'user') {
        users.push({ userId: user.userId, name: user.name || '', role: 'user' })
        seen.add(user.userId)
      }
    }

    try {
      const listed = await store.list()
      for (const { key } of listed.blobs || []) {
        if (!key.startsWith('user:')) continue
        const user = await store.get(key, { type: 'json' })
        if (user?.role === 'user' && !seen.has(user.userId)) {
          users.push({ userId: user.userId, name: user.name || '', role: 'user' })
          seen.add(user.userId)
        }
      }
    } catch {
      // ignore
    }

    users.sort((a, b) => a.userId.localeCompare(b.userId))
    return users
  }

  let users = await readOnce()
  if (users.length === 0) {
    await new Promise((r) => setTimeout(r, 250))
    users = await readOnce()
  }
  return users
}

async function syncUserIndex(userId, remove = false) {
  const store = usersStore()
  const index = (await store.get('index:users', { type: 'json' })) || []
  const next = remove
    ? index.filter((id) => id !== userId)
    : (index.includes(userId) ? index : [...index, userId])
  await store.setJSON('index:users', next)
}

export async function saveUser(user) {
  await usersStore().setJSON(`user:${user.userId}`, user)
  if (user.role === 'user') await syncUserIndex(user.userId, false)
}

export async function removeUser(userId) {
  const store = usersStore()
  await store.delete(`user:${userId}`)
  await syncUserIndex(userId, true)
  const sessions = sessionsStore()
  const listed = await sessions.list()
  for (const { key } of listed.blobs || []) {
    const session = await sessions.get(key, { type: 'json' })
    if (session?.userId === userId) await sessions.delete(key)
  }
}

export async function createSession(user) {
  const token = randomBytes(24).toString('base64url')
  const session = {
    token,
    userId: user.userId,
    name: user.name || '',
    role: user.role,
    expiresAt: new Date(Date.now() + SESSION_MS).toISOString(),
  }
  await sessionsStore().setJSON(`session:${token}`, session)
  return {
    token: session.token,
    userId: session.userId,
    name: session.name,
    role: session.role,
  }
}

export async function getSession(token) {
  if (!token) return null
  const session = await sessionsStore().get(`session:${token}`, { type: 'json' })
  if (!session) return null
  if (new Date(session.expiresAt).getTime() < Date.now()) {
    await sessionsStore().delete(`session:${token}`)
    return null
  }
  return {
    token: session.token,
    userId: session.userId,
    name: session.name || '',
    role: session.role,
  }
}

export async function destroySession(token) {
  if (!token) return
  await sessionsStore().delete(`session:${token}`)
}

export function bearerToken(event) {
  const header = event.headers?.authorization || event.headers?.Authorization || ''
  const parts = header.split(' ')
  if (parts.length === 2 && parts[0].toLowerCase() === 'bearer') return parts[1].trim()
  return header.trim() || null
}

export async function requireMaster(event) {
  const session = await getSession(bearerToken(event))
  if (!session) return { error: json(401, { detail: 'Not authenticated' }) }
  if (session.role !== 'master') return { error: json(403, { detail: 'Master access required' }) }
  return { session }
}

export function parseBody(event) {
  if (!event.body) return {}
  try {
    return JSON.parse(event.isBase64Encoded
      ? Buffer.from(event.body, 'base64').toString('utf8')
      : event.body)
  } catch {
    return {}
  }
}

export function fingerprint(value) {
  return createHash('sha256').update(String(value)).digest('hex').slice(0, 12)
}
