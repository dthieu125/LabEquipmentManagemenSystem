export type PermissionOverrideEffect = 'allow' | 'deny'

export interface BusinessPermission {
  key: string
  name: string
  description: string
  group: string
}

export interface RoleSummary {
  id: string
  name: string
  description: string
  permission_keys: string[]
  is_system: boolean
  is_active: boolean
  user_count: number
  created_at: string
  updated_at: string
}

export interface UserPermissionOverride {
  permission_key: string
  effect: PermissionOverrideEffect
  updated_at: string
}

export interface AccessUser {
  id: string
  email: string
  display_name: string
  first_name: string
  last_name: string
  is_active: boolean
  is_staff: boolean
  is_superuser: boolean
  is_admin_proxy: boolean
  roles: Array<{ id: string; name: string }>
  overrides: UserPermissionOverride[]
  effective_permissions: string[]
  last_login: string | null
  created_at: string
  updated_at: string
}

export interface AdminProxy {
  user_id: string
  email: string
  display_name: string
  delegated_by_email: string
  assigned_at: string
  updated_at: string
}

export interface AdminProxyResponse {
  proxy: AdminProxy | null
}
