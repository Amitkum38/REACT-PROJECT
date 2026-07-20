import {
  bindBlobs,
  bootstrapMasterUser,
  corsPreflight,
  createSession,
  ensureMaster,
  getUser,
  json,
  matchBootstrapMaster,
  parseBody,
  verifyPassword,
} from './_auth-lib.mjs'

export async function handler(event) {
  if (event.httpMethod === 'OPTIONS') return corsPreflight()
  if (event.httpMethod !== 'POST') return json(405, { detail: 'Method not allowed' })

  try {
    bindBlobs(event)
    const seeded = await ensureMaster()
    const body = parseBody(event)
    const userId = String(body.userId || '').trim()
    const password = String(body.password || '')

    let user = await getUser(userId)
    if (!user && seeded?.userId === userId) user = seeded
    if (!user && matchBootstrapMaster(userId, password)) {
      user = bootstrapMasterUser()
      await ensureMaster()
    }

    if (!user || !verifyPassword(password, user.passwordHash)) {
      // Final bootstrap path if stored hash is stale/corrupt
      if (matchBootstrapMaster(userId, password)) {
        user = bootstrapMasterUser()
      } else {
        return json(401, { detail: 'Invalid user ID or password.' })
      }
    }

    const session = await createSession(user)
    return json(200, { ok: true, session })
  } catch (err) {
    return json(500, { detail: err.message || 'Login failed' })
  }
}
