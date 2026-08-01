import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient, fetchAll } from '../api/client'
import type { Equipment } from '../types/inventory'
import { LiveEquipmentPage } from './LiveEquipmentPage'

vi.mock('../api/client', () => ({
  apiClient: { get: vi.fn() },
  fetchAll: vi.fn(),
  getApiErrorMessage: () => 'Request failed.',
}))

vi.mock('../realtime/useRealtime', () => ({
  useRealtime: () => ({ status: 'connected', lastEvent: null }),
}))

const equipment: Equipment = {
  id: 'equipment-1', equipment_id: 'PSU-LIVE-1', name: 'Live Power Supply',
  category: 'category-1', category_name: 'Power Supplies', manufacturer: 'Example', model: 'PS-1',
  serial_number: 'SN-1', status: 'checked_out', current_location: null,
  current_external_location: 'Customer Site A', location_name: 'Customer Site A', location_type: 'external',
  current_custodian: 'user-1', custodian_name: 'Alex Borrower', custodian_email: 'alex@example.com',
  description: '', condition_notes: '', custom_fields: {}, version: 2, archived_at: null,
  created_at: '2026-08-01T00:00:00Z', updated_at: '2026-08-01T00:00:00Z',
}

describe('LiveEquipmentPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(fetchAll).mockResolvedValue([])
    vi.mocked(apiClient.get).mockResolvedValue({
      data: { count: 1, next: null, previous: null, results: [equipment] },
    })
  })

  it('shows the current equipment snapshot and live connection status', async () => {
    render(<LiveEquipmentPage />)

    expect(await screen.findByText('PSU-LIVE-1')).toBeInTheDocument()
    expect(screen.getByText('Customer Site A')).toBeInTheDocument()
    expect(screen.getByText('Alex Borrower')).toBeInTheDocument()
    expect(screen.getByText('Updated live')).toBeInTheDocument()
  })
})
