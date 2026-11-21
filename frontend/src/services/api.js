const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')

async function request(path, options) {
  const headers = { ...(options?.headers || {}) }
  const response = await fetch(`${API_URL}${path}`, { ...options, headers, credentials: 'include' })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    const error = new Error(body.detail || 'Could not reach Misoal. Please try again.')
    error.status = response.status
    throw error
  }
  return response.status === 204 ? null : response.json()
}

export const getPosts = (limit = 20, offset = 0) => request(`/posts?limit=${limit}&offset=${offset}`)
export const getProfile = (id, limit = 20, offset = 0) => request(`/profile/${id}?limit=${limit}&offset=${offset}`)
export const createPost = (text) => request('/posts', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ text }),
})
export const register = (payload) => request('/auth/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...payload, is_private: payload.is_private === true }) })
export const login = (payload) => request('/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })
export const logout = () => request('/auth/logout', { method: 'POST' })
export const getMe = () => request('/auth/me')
export const getPublicCollagePosts = () => request('/posts/public-collage')
export const getMyProfile = (limit = 20, offset = 0) => request(`/profile/me?limit=${limit}&offset=${offset}`)
export const updateMyProfile = (payload) => request('/profile/me', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })
export const likePost = (id) => request(`/posts/${id}/like`, { method: 'POST' })
export const unlikePost = (id) => request(`/posts/${id}/like`, { method: 'DELETE' })
export const getComments = (id, limit = 20, offset = 0) => request(`/posts/${id}/comments?limit=${limit}&offset=${offset}`)
export const addComment = (id, content) => request(`/posts/${id}/comments`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ content }) })
export const deleteComment = (id) => request(`/posts/comments/${id}`, { method: 'DELETE' })
export const followUser = (id) => request(`/users/${id}/follow`, { method: 'POST' })
export const unfollowUser = (id) => request(`/users/${id}/follow`, { method: 'DELETE' })
export const getFollowers = (id, limit = 20, offset = 0) => request(`/users/${id}/followers?limit=${limit}&offset=${offset}`)
export const getFollowing = (id, limit = 20, offset = 0) => request(`/users/${id}/following?limit=${limit}&offset=${offset}`)
export const getExplore = () => request('/explore')
export const searchUsers = (query) => request(`/users/search?q=${encodeURIComponent(query)}`)
