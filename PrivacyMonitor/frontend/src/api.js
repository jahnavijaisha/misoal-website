const API_URL = (import.meta.env.VITE_PRIVACY_MONITOR_API_URL || 'http://localhost:8200').replace(/\/$/, '')

async function request(path, { token, ...options } = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  })
  if (response.status === 204) return null
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = body.detail
    const message = typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map((item) => item.msg).join(', ') : `Request failed (${response.status})`
    const error = new Error(message)
    error.status = response.status
    throw error
  }
  return body
}

export const monitorApi = {
  me: (token) => request('/v1/auth/me', { token }),
  login: (email, password) => request('/v1/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  register: (email, password) => request('/v1/auth/register', { method: 'POST', body: JSON.stringify({ email, password }) }),
  logout: (token) => request('/v1/auth/logout', { token, method: 'POST' }),
  connections: (token) => request('/v1/connections', { token }),
  connect: (token, service_identifier) => request('/v1/connections', { token, method: 'POST', body: JSON.stringify({ service_identifier, consent: true }) }),
  disconnect: (token, id) => request(`/v1/connections/${encodeURIComponent(id)}`, { token, method: 'DELETE' }),
  alerts: (token, includeIgnored) => request(`/v1/alerts?limit=50&offset=0&include_ignored=${includeIgnored}`, { token }),
  ignoreAlert: (token, id) => request(`/v1/alerts/${encodeURIComponent(id)}/ignore`, { token, method: 'POST' }),
  readAlert: (token, id) => request(`/v1/alerts/${encodeURIComponent(id)}/read`, { token, method: 'POST' }),
  blockRequests: (token) => request('/v1/block-requests?limit=50&offset=0', { token }),
  createBlockRequest: (token, alert_id, reason) => request('/v1/block-requests', { token, method: 'POST', body: JSON.stringify({ alert_id, reason }) }),
}
