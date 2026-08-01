import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient, fetchAll } from '../api/client'
import { CalibrationPage } from './CalibrationPage'

vi.mock('../api/client', () => ({
  apiClient: { get: vi.fn(), post: vi.fn() },
  fetchAll: vi.fn(),
  getApiErrorMessage: () => 'Request failed.',
}))

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({
    user: { permissions: ['servicing.calibration_view', 'servicing.calibration_manage'] },
  }),
}))

describe('CalibrationPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(fetchAll).mockResolvedValue([])
    vi.mocked(apiClient.get).mockImplementation((path) => Promise.resolve({
      data: path === '/servicing/calibrations/statistics/'
        ? { total: 1, by_status: { scheduled: 1 }, overdue: 1, due_within_30_days: 1 }
        : {
            count: 1,
            next: null,
            previous: null,
            results: [{
              id: 'cal-1', equipment: 'equipment-1', equipment_id: 'PSU-CAL-1',
              equipment_name: 'Precision Power Supply', status: 'scheduled',
              previous_equipment_status: '', scheduled_date: '2026-07-31',
              performed_at: null, next_due_date: null, result: '', provider: '',
              certificate_number: '', certificate_file: '', notes: '',
              created_by_email: 'admin@example.com', completed_by_email: null,
              is_overdue: true, created_at: '2026-07-01T00:00:00Z',
              updated_at: '2026-07-01T00:00:00Z',
            }],
          },
    }))
  })

  it('shows calibration status and management controls', async () => {
    render(<CalibrationPage />)

    expect(await screen.findByText('PSU-CAL-1')).toBeInTheDocument()
    expect(screen.getByText('Precision Power Supply')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Schedule Calibration/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Start' })).toBeInTheDocument()
  })
})
