import {
  saveDownloadRecord,
  fetchTodayStats,
  fetchDailySummary,
  fetchTodayDownloads,
  fetchDownloadById,
} from '../mera-kisan/services/api.js'

/**
 * Save download/print record on Python backend (SQLite).
 * No localStorage.
 */
export async function recordFarmerDownload({
  userId,
  farmerData,
  photoBase64 = null,
  format = 'pdf',
  scheme = 'mera-kisan',
}) {
  if (!userId) return null
  return saveDownloadRecord({
    userId,
    farmerData,
    photoBase64,
    format,
    scheme,
  })
}

export async function getTodayFarmerCount(userId) {
  if (!userId) return { downloads: 0, farmers: 0, records: [] }
  return fetchTodayStats(userId)
}

export async function getDailySummary(userId, days = 7) {
  if (!userId) return []
  const body = await fetchDailySummary(userId, days)
  return body.days || []
}

export async function getTodayDownloads(userId) {
  if (!userId) return []
  return fetchTodayDownloads(userId)
}

export async function getDownloadById(id) {
  if (!id) return null
  return fetchDownloadById(id)
}
