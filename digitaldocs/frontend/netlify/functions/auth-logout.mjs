import { bearerToken, bindBlobs, corsPreflight, destroySession, json } from './_auth-lib.mjs'

export async function handler(event) {
  if (event.httpMethod === 'OPTIONS') return corsPreflight()
  if (event.httpMethod !== 'POST') return json(405, { detail: 'Method not allowed' })

  try {
    bindBlobs(event)
    await destroySession(bearerToken(event))
    return json(200, { ok: true })
  } catch (err) {
    return json(500, { detail: err.message || 'Logout failed' })
  }
}
