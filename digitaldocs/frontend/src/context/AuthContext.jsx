import { createContext, useCallback, useContext, useMemo, useState } from 'react'
import {
  createUser as apiCreateUser,
  updateUser as apiUpdateUser,
  deleteUser as apiDeleteUser,
  fetchSession,
  fetchUsers as apiFetchUsers,
  loginMaster as apiLoginMaster,
  loginUser as apiLoginUser,
  logout as apiLogout,
} from '../utils/auth.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [session, setSession] = useState(() => {
    try {
      return fetchSession()
    } catch {
      return null
    }
  })

  const refreshSession = useCallback(() => {
    try {
      const current = fetchSession()
      setSession(current)
      return current
    } catch {
      setSession(null)
      return null
    }
  }, [])

  const loginMaster = useCallback(async (userId, password) => {
    const result = await apiLoginMaster(userId, password)
    if (result.ok) setSession(result.session)
    return result
  }, [])

  const loginUser = useCallback(async (userId, password) => {
    const result = await apiLoginUser(userId, password)
    if (result.ok) setSession(result.session)
    return result
  }, [])

  const logout = useCallback(async () => {
    try {
      await apiLogout()
    } finally {
      setSession(null)
    }
  }, [])

  const value = useMemo(
    () => ({
      session,
      loading: false,
      isMasterLoggedIn: session?.role === 'master',
      isUserLoggedIn: session?.role === 'user',
      loginMaster,
      loginUser,
      logout,
      refreshSession,
      fetchUsers: apiFetchUsers,
      createUser: apiCreateUser,
      updateUser: apiUpdateUser,
      deleteUser: apiDeleteUser,
    }),
    [session, loginMaster, loginUser, logout, refreshSession],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
