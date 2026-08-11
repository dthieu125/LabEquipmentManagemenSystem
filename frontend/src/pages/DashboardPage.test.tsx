import { fireEvent, render, screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient } from '../api/client'
import { DashboardPage } from './DashboardPage'

vi.mock('../api/client', () => ({
  apiClient: { get: vi.fn() },
  getApiErrorMessage: () => 'Request failed.',
}))

vi.mock('../realtime/useRealtime', () => ({
  useRealtime: () => ({ status: 'connected', lastEvent: null }),
}))

vi.mock('wouter', () => ({ useLocation: () => ['/', vi.fn()] }))

describe('DashboardPage', () => {
  beforeEach(() => {
    window.localStorage.clear()
    vi.clearAllMocks()
    vi.mocked(apiClient.get).mockResolvedValue({
      data: {
        metrics: {
          total_equipment: 12,
          available_equipment: 8,
          checked_out_equipment: 3,
          outside_lab_equipment: 2,
          inside_lab_equipment: 10,
          unassigned_equipment: 0,
          category_count: 4,
          owner_count: 1,
          active_borrowers: 2,
          overdue_transactions: 1,
        },
        by_status: [{ status: 'available', label: 'Available', count: 8 }],
        by_category: [{ category_id: 'category-1', label: 'Power Supplies', count: 5 }],
        by_location: [{ location_id: 'location-1', label: 'Lab A', count: 10 }],
        by_owner: [{ owner_id: 'user-1', label: 'Alex Borrower', count: 1 }],
        owners: [
          {
            user_id: 'user-1',
            name: 'Alex Borrower',
            email: 'alex@example.com',
            equipment_count: 1,
            equipment: [{ id: 'equipment-1', equipment_id: 'PSU-1', name: 'Power Supply', destination: 'Site A' }],
          },
        ],
        recent_activity: [
          {
            id: 'activity-1',
            action: 'equipment.checked_out',
            entity_type: 'equipment',
            entity_id: 'equipment-1',
            actor_email: 'admin@example.com',
            changes: {},
            created_at: '2026-08-01T00:00:00Z',
          },
        ],
        generated_at: '2026-08-01T00:00:00Z',
      },
    })
  })

  it('shows live inventory and custody analytics', async () => {
    render(<DashboardPage />)

    expect(await screen.findByText('Live updates connected')).toBeInTheDocument()
    expect(screen.getByText('12')).toBeInTheDocument()
    expect(screen.getAllByText('Power Supplies').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Alex Borrower').length).toBeGreaterThan(0)
    expect(screen.getByText('alex@example.com')).toBeInTheDocument()
    expect(screen.getByText(/equipment · checked out/i)).toBeInTheDocument()
  })

  it('switches breakdown charts between list, pie, donut, and bar', async () => {
    render(<DashboardPage />)

    expect((await screen.findAllByText('Power Supplies')).length).toBeGreaterThan(0)

    const statusCard = screen.getByText('Equipment by Status').closest('.ant-card')
    expect(statusCard).not.toBeNull()
    const scope = within(statusCard as HTMLElement)

    fireEvent.click(scope.getByText('Pie'))
    expect(scope.getByRole('img', { name: 'Pie chart' })).toBeInTheDocument()

    fireEvent.click(scope.getByText('Donut'))
    expect(scope.getByRole('img', { name: 'Donut chart' })).toBeInTheDocument()

    fireEvent.click(scope.getByText('Bar'))
    expect(scope.getByRole('img', { name: 'Bar chart' })).toBeInTheDocument()

    fireEvent.click(scope.getByText('List'))
    expect(scope.queryByRole('img')).not.toBeInTheDocument()
    expect(scope.getAllByText('Available').length).toBeGreaterThan(0)
  })
})
