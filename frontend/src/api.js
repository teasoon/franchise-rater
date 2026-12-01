const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

async function request(path, { signal, ...options } = {}) {
  const headers = { Accept: 'application/json', ...(options.headers || {}) }
  if (options.body) headers['Content-Type'] = 'application/json'

  let response
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers, signal })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error('Cannot reach the API. Is the backend running?')
  }

  if (!response.ok) {
    const ref = response.headers.get('X-Request-ID')
    let detail = `Request failed (${response.status})`
    try {
      const data = await response.json()
      if (typeof data?.detail === 'string') detail = data.detail
      else if (Array.isArray(data?.detail)) detail = 'Invalid request.'
      else if (data?.request_id) detail += ` [ref ${data.request_id}]`
    } catch {
      if (ref) detail += ` [ref ${ref}]`
    }
    throw new Error(detail)
  }

  try {
    return await response.json()
  } catch {
    throw new Error('The API returned an unreadable response. Please try again.')
  }
}

export function searchTitles(query, signal) {
  return request(`/api/search?q=${encodeURIComponent(query)}`, { signal })
}

export function getFranchise(mediaType, id, signal) {
  return request(`/api/franchise/${mediaType}/${id}`, { signal })
}

export function getAIAnalysis(mediaType, id, signal) {
  return request(`/api/ai/analyze/${mediaType}/${id}`, { signal })
}

export function captureFranchise(mediaType, id, adminToken = '') {
  return request(`/api/ai/capture/${mediaType}/${id}`, {
    method: 'POST',
    headers: adminToken ? { 'X-AI-Admin-Token': adminToken } : {},
  })
}

export function trainAIModel(adminToken = '') {
  return request('/api/ai/train', {
    method: 'POST',
    headers: adminToken ? { 'X-AI-Admin-Token': adminToken } : {},
  })
}
