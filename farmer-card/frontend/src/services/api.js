const _apiUrl = import.meta.env.VITE_API_URL;
const API_BASE =
  _apiUrl === undefined || _apiUrl === null ? 'http://127.0.0.1:8000' : _apiUrl;

async function handleResponse(response) {
  if (!response.ok) {
    let detail = 'Request failed';
    try {
      const body = await response.json();
      detail = body.detail?.errors?.join?.(', ') || body.detail || detail;
    } catch {
      detail = await response.text();
    }
    throw new Error(detail);
  }
  return response;
}

export async function checkHealth() {
  const res = await fetch(`${API_BASE}/api/health`);
  await handleResponse(res);
  return res.json();
}

export async function extractFromPdf(file) {
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch(`${API_BASE}/api/extract`, {
    method: 'POST',
    body: formData,
  });
  await handleResponse(res);
  return res.json();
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

export { API_BASE };
