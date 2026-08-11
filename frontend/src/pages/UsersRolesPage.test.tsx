import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient, fetchAll } from '../api/client'
import { UsersRolesPage } from './UsersRolesPage'

vi.mock('../api/client', () => ({
  apiClient: { get: vi.fn(), post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn() },
  fetchAll: vi.fn(),
  getApiErrorMessage: () => 'Request failed.',
}))

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({
    user: {
      id: 'admin-1',
      permissions: ['users.view', 'users.manage', 'roles.manage', 'permissions.manage'],
      is_administrator: true,
      is_admin_proxy: false,
    },
    refreshUser: vi.fn(),
  }),
}))

describe('UsersRolesPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(apiClient.get).mockImplementation(async (path: string) => {
      if (path === '/auth/admin-proxy/') return { data: { proxy: null } }
      return {
        data: {
          count: 1,
          next: null,
          previous: null,
          results: [{
            id: 'user-1', email: 'technician@example.com', display_name: 'Lab Technician',
            first_name: '', last_name: '', is_active: true, is_staff: false,
            is_superuser: false, is_admin_proxy: false,
            roles: [{ id: 'role-1', name: 'Technician' }],
            overrides: [], effective_permissions: ['equipment.view'], last_login: null,
            created_at: '2026-08-01T00:00:00Z', updated_at: '2026-08-01T00:00:00Z',
          }],
        },
      }
    })
    vi.mocked(fetchAll).mockImplementation((path) => Promise.resolve(
      path === '/auth/roles/'
        ? [{ id: 'role-1', name: 'Technician', description: 'Lab operations', permission_keys: ['equipment.view'], is_system: true, is_active: true, user_count: 1, created_at: '', updated_at: '' }]
        : [{ key: 'equipment.view', name: 'View equipment', description: '', group: 'Equipment' }],
    ))
  })

  it('shows users, roles, and access management actions', async () => {
    render(<UsersRolesPage />)

    expect(await screen.findByText('Lab Technician')).toBeInTheDocument()
    expect(screen.getByText('technician@example.com')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Add User/ })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Roles' })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Permission Catalog' })).toBeInTheDocument()
    expect(screen.getByText('Administrator Proxy')).toBeInTheDocument()
  })
})
