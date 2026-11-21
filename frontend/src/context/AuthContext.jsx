import { createContext, useContext, useEffect, useState } from 'react'
import { getMe, login as loginRequest, logout as logoutRequest, register as registerRequest } from '../services/api'

const AuthContext = createContext(null)

function normalizeUser(user) {
  return user ? { ...user, is_private: user.is_private === true } : null
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [authError, setAuthError] = useState('')

  useEffect(() => {
    getMe()
      .then((currentUser) => setUser(normalizeUser(currentUser)))
      .catch((error) => {
        setUser(null)
        if (error.status !== 401) setAuthError('Could not restore your Misoal session. Check that the backend is running, then sign in again.')
      })
      .finally(() => setLoading(false))
  }, [])

  async function completeAuth(action, payload) {
    const result = await action(payload)
    const authenticatedUser = normalizeUser(result.user)
    setUser(authenticatedUser)
    setAuthError('')
    return authenticatedUser
  }

  async function logout() {
    try { await logoutRequest() } catch (error) { if (error.status !== 401) throw error }
    setUser(null)
    setAuthError('')
  }

  return <AuthContext.Provider value={{ user, loading, authError, login: (payload) => completeAuth(loginRequest, payload), register: (payload) => completeAuth(registerRequest, payload), logout, setUser }}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used within AuthProvider')
  return context
}
