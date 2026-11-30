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
    let detail = `Request failed (${response.status})`
    try {
      const data = await response.json()
      if (typeof data?.detail === 'string') detail = data.detail
      else if (Array.isArray(data?.detail)) detail = 'Invalid request.'
    } catch {
      /* non-JSON error body */
    }
    throw new Error(detail)
  }

  return response.json()
}

export function searchTitles(query, signal) {
  return request(`/api/search?q=${encodeURIComponent(query)}`, { signal })
}

export function getFranchise(mediaType, id, signal) {
  return request(`/api/franchise/${mediaType}/${id}`, { signal })
}

export function getVerdict(franchise, signal) {
  const payload = {
    id: franchise.id,
    media_type: franchise.media_type,
    title: franchise.title,
    entries: franchise.entries,
    stats: franchise.stats,
  }
  return request('/api/verdict', {
    method: 'POST',
    body: JSON.stringify(payload),
    signal,
  })
}

export function getHealth(signal) {
  return request('/api/health', { signal })
}
