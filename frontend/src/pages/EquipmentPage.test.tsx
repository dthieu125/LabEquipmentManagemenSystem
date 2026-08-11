import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient, fetchAll } from '../api/client'
import type { Equipment, EquipmentCategory, EquipmentLocation } from '../types/inventory'
import { EquipmentPage } from './EquipmentPage'

vi.mock('../api/client', () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
  fetchAll: vi.fn(),
  getApiErrorMessage: () => 'Request failed.',
}))

const category: EquipmentCategory = {
  id: 'category-1',
  code: 'POWER',
  name: 'Power Supplies',
  description: '',
  is_active: true,
  equipment_count: 1,
}

const location: EquipmentLocation = {
  id: 'location-1',
  code: 'LAB-A',
  name: 'Lab A',
  location_type: 'lab',
  parent: null,
  parent_name: null,
  description: '',
  is_active: true,
  equipment_count: 1,
}

const equipment: Equipment = {
  id: 'equipment-1',
  equipment_id: 'PSU-0001',
  name: 'DC Power Supply',
  category: category.id,
  category_name: category.name,
  manufacturer: 'Example Instruments',
  model: 'PS-3005',
  serial_number: 'SN-001',
  status: 'available',
  current_location: location.id,
  current_external_location: '',
  location_name: location.name,
  location_type: 'lab',
  owner: null,
  owner_name: null,
  owner_email: null,
  description: '',
  condition_notes: '',
  custom_fields: { part_number: 'PN-3005-A' },
  version: 1,
  archived_at: null,
  created_at: '2026-08-01T00:00:00Z',
  updated_at: '2026-08-01T00:00:00Z',
}

describe('EquipmentPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.removeItem('lab-equipment.equipment-page-size')
    vi.mocked(fetchAll).mockImplementation(async (path: string) => {
      if (path.includes('categories')) return [category]
      if (path.includes('locations')) return [location]
      return []
    })
    vi.mocked(apiClient.get).mockImplementation(async (path: string) => {
      if (path.includes('statistics')) {
        return {
          data: { total: 1, categories: 1, by_status: { available: 1 } },
        }
      }
      return {
        data: { count: 1, next: null, previous: null, results: [equipment] },
      }
    })
  })

  it('loads inventory metrics and the equipment table', async () => {
    render(<EquipmentPage />)

    expect(await screen.findByText('PSU-0001')).toBeInTheDocument()
    expect(screen.getByText('DC Power Supply')).toBeInTheDocument()
    expect(screen.getByText('Power Supplies')).toBeInTheDocument()
    expect(screen.getByText('Lab A')).toBeInTheDocument()
    expect(screen.getByText('Total Equipment')).toBeInTheDocument()
    expect(apiClient.get).toHaveBeenCalledWith(
      '/inventory/equipment/',
      expect.objectContaining({ params: expect.objectContaining({ page_size: 100 }) }),
    )
  })

  it('opens the add equipment workflow', async () => {
    render(<EquipmentPage />)
    await screen.findByText('PSU-0001')

    fireEvent.click(screen.getByRole('button', { name: /Add Equipment/ }))

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument()
    })
    expect(screen.getByText('Core information')).toBeInTheDocument()
    expect(screen.getByLabelText('Equipment ID')).toBeInTheDocument()
  })
})
