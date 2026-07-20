/**
 * Proxies card/download Python API calls to CARD_API_URL (HTTPS).
 * Auth routes (/api/auth/*, /api/users*) stay on Netlify Functions.
 */
export default async (request, context) => {
  const base = Deno.env.get('CARD_API_URL') || Deno.env.get('VITE_API_URL')
  if (!base) {
    return Response.json(
      {
        detail:
          'Card API is not configured. Set CARD_API_URL in Netlify environment variables to your public Python API HTTPS URL.',
        offline: true,
      },
      { status: 503 },
    )
  }

  const incoming = new URL(request.url)
  const targetBase = base.replace(/\/$/, '')
  const targetUrl = `${targetBase}${incoming.pathname}${incoming.search}`

  const headers = new Headers(request.headers)
  headers.delete('host')

  const init = {
    method: request.method,
    headers,
    redirect: 'manual',
  }

  if (request.method !== 'GET' && request.method !== 'HEAD') {
    init.body = await request.arrayBuffer()
  }

  try {
    const upstream = await fetch(targetUrl, init)
    const outHeaders = new Headers(upstream.headers)
    outHeaders.set('Access-Control-Allow-Origin', '*')
    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: outHeaders,
    })
  } catch (err) {
    return Response.json(
      {
        detail: `Card API unreachable: ${err?.message || 'network error'}`,
        offline: true,
      },
      { status: 502 },
    )
  }
}

export const config = {
  path: [
    '/api/health',
    '/api/extract',
    '/api/validate',
    '/api/preview',
    '/api/generate-pdf',
    '/api/generate-jpg',
    '/api/upload-photo',
    '/api/downloads',
    '/api/downloads/*',
  ],
}
