import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient, fetchAll } from '../api/client'
import { MaintenancePage } from './MaintenancePage'

vi.mock('../api/client', () => ({
  apiClient: { get: vi.fn(), post: vi.fn() },
  fetchAll: vi.fn(),
  getApiErrorMessage: () => 'Request failed.',
}))

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({
    user: { permissions: ['servicing.maintenance_view', 'servicing.maintenance_manage'] },
  }),
}))

describe('MaintenancePage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(fetchAll).mockResolvedValue([])
    vi.mocked(apiClient.get).mockImplementation((path) => Promise.resolve({
      data: path === '/servicing/maintenance/statistics/'
        ? { total: 1, by_status: { in_progress: 1 }, overdue: 0, scheduled_today: 0 }
        : {
            count: 1,
            next: null,
            previous: null,
            results: [{
              id: 'maint-1', equipment: 'equipment-1', equipment_id: 'OSC-MNT-1',
              equipment_name: 'Digital Oscilloscope', maintenance_type: 'corrective',
              status: 'in_progress', previous_equipment_status: 'damaged',
              title: 'Repair input channel', description: 'Channel one has no signal',
              scheduled_date: '2026-08-01', started_at: '2026-08-01T01:00:00Z',
              completed_at: null, technician: null, technician_email: null, vendor: '',
              resolution: '', cost: '0.00', return_to_service: true,
              created_by_email: 'admin@example.com', completed_by_email: null,
              is_overdue: false, created_at: '2026-08-01T00:00:00Z',
              updated_at: '2026-08-01T01:00:00Z',
            }],
          },
    }))
  })

  it('shows maintenance work orders and completion action', async () => {
    render(<MaintenancePage />)

    expect(await screen.findByText('OSC-MNT-1')).toBeInTheDocument()
    expect(screen.getByText('Repair input channel')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Create Work Order/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Complete' })).toBeInTheDocument()
  })
})
