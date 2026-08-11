import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient } from '../api/client'
import { SystemSettingsPage } from './SystemSettingsPage'

vi.mock('../api/client', () => ({
  apiClient: { get: vi.fn(), post: vi.fn() },
  getApiErrorMessage: () => 'Request failed.',
}))

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({ user: { is_administrator: true } }),
}))

describe('SystemSettingsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(apiClient.get).mockResolvedValue({
      data: {
        version: 'release-42',
        build_sha: 'abc123',
        deployed_at: '2026-08-08T10:00:00Z',
        previous_stable_version: 'release-41',
        rollback_configured: true,
        poll_interval_seconds: 60,
      },
    })
  })

  it('shows the active and previous release to a permanent administrator', async () => {
    render(<SystemSettingsPage />)

    expect(await screen.findByText('release-42')).toBeInTheDocument()
    expect(screen.getByText('release-41')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Roll Back to Previous Stable Version/ })).toBeEnabled()
  })
})
