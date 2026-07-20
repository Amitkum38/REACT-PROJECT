const _cardApiUrl = import.meta.env.VITE_CARD_API_URL || import.meta.env.VITE_API_URL
// Dev: '' → Vite proxies /api to local Python :8000
// Prod: set VITE_CARD_API_URL to public HTTPS Python API (Cloudflare tunnel / Render / etc.)
const API_BASE =
  import.meta.env.DEV
    ? ''
    : (_cardApiUrl === undefined || _cardApiUrl === null || _cardApiUrl === '')
      ? ''
      : _cardApiUrl


async function handleResponse(response) {
  if (!response.ok) {
    let detail = 'Request failed';
    try {
      const body = await response.json();
      detail = body.detail?.errors?.join?.(', ') || body.detail || detail;
    } catch {
      detail = await response.text();
    }
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
  }
  return response;
}

export async function checkHealth() {
  const res = await fetch(`${API_BASE}/api/health`)
  await handleResponse(res)
  return res.json()
}

async function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

export async function extractFromPdf(file, { onProgress } = {}) {
  const report = (progress, message) => {
    if (typeof onProgress === 'function') onProgress({ progress, message })
  }

  // 1) Async job path (best for Render free timeout limits)
  const startForm = new FormData()
  startForm.append('file', file)
  const startRes = await fetch(`${API_BASE}/api/extract/start`, {
    method: 'POST',
    body: startForm,
  })

  if (startRes.ok) {
    const started = await startRes.json()
    const jobId = started.job_id
    if (!jobId) throw new Error('Extract job missing id')

      const deadline = Date.now() + 90000
      while (Date.now() < deadline) {
        await sleep(800)
        const statusRes = await fetch(`${API_BASE}/api/extract/jobs/${encodeURIComponent(jobId)}`)
        await handleResponse(statusRes)
        const job = await statusRes.json()
        report(Math.max(5, Math.min(99, Number(job.progress) || 10)), job.message || 'Processing…')
        if (job.status === 'done' && job.result) return job.result
        if (job.status === 'error') throw new Error(job.error || 'PDF extraction failed')
      }
      throw new Error('Extraction timed out. Please retry — keep PDF small (Farmer Registry).')
  }

  // 2) Fallback sync extract (older API / local)
  if (startRes.status !== 404) {
    await handleResponse(startRes)
  }

  const syncForm = new FormData()
  syncForm.append('file', file)
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 120000)
  try {
    report(50, 'Extracting…')
    const res = await fetch(`${API_BASE}/api/extract`, {
      method: 'POST',
      body: syncForm,
      signal: controller.signal,
    })
    await handleResponse(res)
    return res.json()
  } catch (err) {
    if (err?.name === 'AbortError') {
      throw new Error('Extraction timed out. Please try a smaller PDF or retry.')
    }
    throw err
  } finally {
    clearTimeout(timer)
  }
}


export async function validateFarmerData(data) {
  const res = await fetch(`${API_BASE}/api/validate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  await handleResponse(res);
  return res.json();
}

export async function getCardPreview(data, photoBase64) {
  const res = await fetch(`${API_BASE}/api/preview`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ data, photo_base64: photoBase64 }),
  });
  await handleResponse(res);
  return res.json();
}

export async function generateCardPdf(data, photoBase64) {
  const res = await fetch(`${API_BASE}/api/generate-pdf`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ data, photo_base64: photoBase64 }),
  });
  await handleResponse(res);
  return res.blob();
}

export async function generateCardJpg(data, photoBase64) {
  const res = await fetch(`${API_BASE}/api/generate-jpg`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ data, photo_base64: photoBase64 }),
  });
  await handleResponse(res);
  return res.blob();
}

export async function uploadPhoto(file) {
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch(`${API_BASE}/api/upload-photo`, {
    method: 'POST',
    body: formData,
  });
  await handleResponse(res);
  return res.json();
}

export async function saveDownloadRecord({ userId, farmerData, photoBase64, format = 'pdf', scheme = 'mera-kisan' }) {
  const res = await fetch(`${API_BASE}/api/downloads`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      user_id: userId,
      format,
      scheme,
      data: farmerData,
      photo_base64: photoBase64,
    }),
  });
  await handleResponse(res);
  return res.json();
}

export async function fetchTodayStats(userId) {
  const res = await fetch(`${API_BASE}/api/downloads/stats/today?user_id=${encodeURIComponent(userId)}`);
  await handleResponse(res);
  return res.json();
}

export async function fetchDailySummary(userId, days = 7) {
  const res = await fetch(
    `${API_BASE}/api/downloads/stats/daily?user_id=${encodeURIComponent(userId)}&days=${days}`
  );
  await handleResponse(res);
  return res.json();
}

export async function fetchTodayDownloads(userId) {
  const today = new Date().toISOString().slice(0, 10);
  const res = await fetch(
    `${API_BASE}/api/downloads?user_id=${encodeURIComponent(userId)}&date=${today}`
  );
  await handleResponse(res);
  const body = await res.json();
  return body.items || [];
}

export async function fetchDownloadById(id) {
  const res = await fetch(`${API_BASE}/api/downloads/${encodeURIComponent(id)}`);
  await handleResponse(res);
  return res.json();
}

export { API_BASE };
