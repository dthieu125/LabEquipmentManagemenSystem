import { createContext } from 'react'

export interface CurrentUser {
  id: string
  email: string
  display_name: string
  first_name: string
  last_name: string
  is_staff: boolean
  is_superuser: boolean
  is_administrator: boolean
  is_admin_proxy: boolean
  permissions: string[]
  roles: string[]
}

export interface AuthContextValue {
  user: CurrentUser | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
  refreshUser: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)
