import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient, fetchAll } from '../api/client'
import type {
  BorrowTransaction,
  Equipment,
  EquipmentLocation,
  UserDirectoryEntry,
} from '../types/inventory'
import { BorrowReturnPage } from './BorrowReturnPage'

vi.mock('../api/client', () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
  },
  fetchAll: vi.fn(),
  getApiErrorMessage: () => 'Request failed.',
}))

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

const borrower: UserDirectoryEntry = {
  id: 'user-2',
  email: 'borrower@example.com',
  display_name: 'Alex Borrower',
  first_name: 'Alex',
  last_name: 'Borrower',
  name: 'Alex Borrower',
}

const availableEquipment: Equipment = {
  id: 'equipment-2',
  equipment_id: 'OSC-0002',
  name: 'Digital Oscilloscope',
  category: 'category-1',
  category_name: 'Oscilloscopes',
  manufacturer: '',
  model: '',
  serial_number: '',
  status: 'available',
  current_location: location.id,
  current_external_location: '',
  location_name: location.name,
  location_type: 'lab',
  current_custodian: null,
  custodian_name: null,
  custodian_email: null,
  description: '',
  condition_notes: '',
  custom_fields: {},
  version: 1,
  archived_at: null,
  created_at: '2026-08-01T00:00:00Z',
  updated_at: '2026-08-01T00:00:00Z',
}

const borrowTransaction: BorrowTransaction = {
  id: 'transaction-1',
  transaction_number: 'BR-20260801-ABCD1234',
  borrower: borrower.id,
  borrower_name: borrower.name,
  borrower_email: borrower.email,
  issued_by: 'user-1',
  issued_by_email: 'admin@example.com',
  purpose: 'Customer verification',
  destination_type: 'outside_lab',
  destination_location: null,
  external_destination: 'Customer Site A',
  checked_out_at: '2026-08-01T00:00:00Z',
  due_at: '2026-08-08T00:00:00Z',
  status: 'open',
  notes: '',
  is_overdue: false,
  open_item_count: 1,
  items: [
    {
      id: 'item-1',
      equipment: 'equipment-1',
      equipment_id: 'PSU-0001',
      equipment_name: 'DC Power Supply',
      category_name: 'Power Supplies',
      checkout_condition: 'Operational',
      returned_at: null,
      return_location: null,
      return_condition: '',
      return_notes: '',
      received_by: null,
      is_returned: false,
    },
  ],
  created_at: '2026-08-01T00:00:00Z',
  updated_at: '2026-08-01T00:00:00Z',
}

describe('BorrowReturnPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(fetchAll).mockImplementation(async (path: string) => {
      if (path.includes('equipment')) return [availableEquipment]
      if (path.includes('locations')) return [location]
      return [borrower]
    })
    vi.mocked(apiClient.get).mockImplementation(async (path: string) => {
      if (path.includes('statistics')) {
        return {
          data: {
            active_transactions: 1,
            checked_out_equipment: 1,
            overdue_transactions: 0,
            active_borrowers: 1,
          },
        }
      }
      return {
        data: {
          count: 1,
          next: null,
          previous: null,
          results: [borrowTransaction],
        },
      }
    })
  })

  it('shows active custody and opens the checkout form', async () => {
    render(<BorrowReturnPage />)

    expect(await screen.findByText('BR-20260801-ABCD1234')).toBeInTheDocument()
    expect(screen.getByText('PSU-0001')).toBeInTheDocument()
    expect(screen.getByText('Customer Site A')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Checkout Equipment/ }))

    await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument())
    expect(screen.getByLabelText('Purpose')).toBeInTheDocument()
  })

  it('opens the partial return workflow for outstanding items', async () => {
    render(<BorrowReturnPage />)
    await screen.findByText('BR-20260801-ABCD1234')

    fireEvent.click(screen.getByRole('button', { name: 'Return' }))

    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText(/PSU-0001/)).toBeInTheDocument()
    expect(within(dialog).getByLabelText('Return Location')).toBeInTheDocument()
  })
})
