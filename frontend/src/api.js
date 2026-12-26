const API_BASE = '/api'

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options)
  const contentType = res.headers.get('content-type') || ''
  const data = contentType.includes('application/json') ? await res.json() : null
  if (!res.ok) {
    const detail = data?.detail
    if (Array.isArray(detail)) {
      throw new Error(detail.map((d) => `${d.loc?.slice(-1)[0] || 'input'}: ${d.msg}`).join('; '))
    }
    throw new Error(detail || `HTTP ${res.status}`)
  }
  return data
}

export const api = {
  health: () => request('/health'),
  modelInfo: () => request('/model-info'),
  dashboardSummary: () => request('/dashboard/summary'),
  predictSingle: (payload) =>
    request('/predict', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  predictBatch: (file) => {
    const form = new FormData()
    form.append('file', file)
    return request('/predict/batch', { method: 'POST', body: form })
  },
  listPredictions: (params = {}) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && String(v).trim() !== '') qs.set(k, v)
    })
    return request(`/predictions?${qs.toString()}`)
  },
}
