import { type ReactNode, useEffect, useMemo, useState } from 'react'

import { apiClient, tokenStorage } from '../api/client'
import { AuthContext, type AuthContextValue, type CurrentUser } from './context'

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<CurrentUser | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const handleExpired = () => {
      tokenStorage.clear()
      setUser(null)
    }
    window.addEventListener('auth:expired', handleExpired)

    const restoreSession = async () => {
      if (!tokenStorage.getAccess() && !tokenStorage.getRefresh()) {
        setLoading(false)
        return
      }
      try {
        const response = await apiClient.get<CurrentUser>('/auth/me/')
        setUser(response.data)
      } catch {
        tokenStorage.clear()
      } finally {
        setLoading(false)
      }
    }
    void restoreSession()
    return () => window.removeEventListener('auth:expired', handleExpired)
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      loading,
      login: async (email: string, password: string) => {
        const tokenResponse = await apiClient.post<{ access: string; refresh: string }>(
          '/auth/token/',
          { email, password },
        )
        tokenStorage.set(tokenResponse.data.access, tokenResponse.data.refresh)
        const profileResponse = await apiClient.get<CurrentUser>('/auth/me/')
        setUser(profileResponse.data)
      },
      logout: () => {
        tokenStorage.clear()
        setUser(null)
      },
      refreshUser: async () => {
        const response = await apiClient.get<CurrentUser>('/auth/me/')
        setUser(response.data)
      },
    }),
    [loading, user],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
