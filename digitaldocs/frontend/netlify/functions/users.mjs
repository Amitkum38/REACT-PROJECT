import {
  bindBlobs,
  corsPreflight,
  ensureMaster,
  getUser,
  hashPassword,
  json,
  listRegularUsers,
  parseBody,
  removeUser,
  requireMaster,
  saveUser,
} from './_auth-lib.mjs'

function userIdFromPath(event) {
  const raw = event.path || ''
  const parts = raw.split('/').filter(Boolean)
  const idx = parts.findIndex((p) => p === 'users')
  if (idx >= 0 && parts[idx + 1]) return decodeURIComponent(parts[idx + 1])
  return null
}

export async function handler(event) {
  if (event.httpMethod === 'OPTIONS') return corsPreflight()

  try {
    bindBlobs(event)
    await ensureMaster()
    const master = await requireMaster(event)
    if (master.error) return master.error

    const method = event.httpMethod

    if (method === 'GET') {
      return json(200, { users: await listRegularUsers() })
    }

    if (method === 'POST') {
      const body = parseBody(event)
      const userId = String(body.userId || '').trim()
      const password = String(body.password || '')
      const name = String(body.name || '').trim()

      if (!userId) return json(400, { detail: 'User ID is required.' })
      if (password.length < 4) return json(400, { detail: 'Password must be at least 4 characters.' })
      if (await getUser(userId)) return json(400, { detail: 'User ID already exists.' })

      const now = new Date().toISOString()
      await saveUser({
        userId,
        name,
        role: 'user',
        passwordHash: hashPassword(password),
        createdAt: now,
        updatedAt: now,
      })
      return json(200, { ok: true, user: { userId, name, role: 'user' } })
    }

    const targetId = userIdFromPath(event)
    if (!targetId) return json(400, { detail: 'User ID is required.' })

    if (method === 'PATCH') {
      const body = parseBody(event)
      const password = String(body.password || '')
      const name = String(body.name || '').trim()
      if (password && password.length < 4) {
        return json(400, { detail: 'Password must be at least 4 characters.' })
      }

      const existing = await getUser(targetId)
      if (!existing || existing.role !== 'user') return json(400, { detail: 'User not found.' })

      await saveUser({
        ...existing,
        name,
        updatedAt: new Date().toISOString(),
        ...(password ? { passwordHash: hashPassword(password) } : {}),
      })
      return json(200, { ok: true, user: { userId: targetId, name, role: 'user' } })
    }

    if (method === 'DELETE') {
      const existing = await getUser(targetId)
      if (!existing || existing.role !== 'user') return json(400, { detail: 'User not found.' })
      await removeUser(targetId)
      return json(200, { ok: true })
    }

    return json(405, { detail: 'Method not allowed' })
  } catch (err) {
    return json(500, { detail: err.message || 'Users API failed' })
  }
}
