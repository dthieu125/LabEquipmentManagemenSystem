import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient, fetchAll } from '../api/client'
import type { ExportJob, ImportJob } from '../types/dataExchange'
import { DataExchangePage } from './DataExchangePage'

vi.mock('../api/client', () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
  },
  fetchAll: vi.fn(),
  getApiErrorMessage: () => 'Request failed.',
}))

const importJob: ImportJob = {
  id: 'import-1',
  original_filename: 'equipment.csv',
  file_format: 'csv',
  status: 'preview_ready',
  mode: 'upsert',
  source_columns: ['Equipment ID', 'Name'],
  suggested_mapping: { 'Equipment ID': 'equipment_id', Name: 'name' },
  column_mapping: {},
  preview_rows: [{ 'Equipment ID': 'PSU-100', Name: 'Power Supply' }],
  summary: { total_rows: 1, previewed_rows: 1 },
  error_message: '',
  has_error_report: false,
  created_by: 'user-1',
  created_by_email: 'admin@example.com',
  confirmed_at: null,
  started_at: null,
  completed_at: null,
  created_at: '2026-08-01T00:00:00Z',
  updated_at: '2026-08-01T00:00:00Z',
}

const exportJob: ExportJob = {
  id: 'export-1',
  file_format: 'xlsx',
  status: 'completed',
  filters: {},
  selected_fields: ['equipment_id', 'name'],
  row_count: 3,
  error_message: '',
  has_result_file: true,
  created_by: 'user-1',
  created_by_email: 'admin@example.com',
  started_at: '2026-08-01T00:00:00Z',
  completed_at: '2026-08-01T00:00:01Z',
  created_at: '2026-08-01T00:00:00Z',
  updated_at: '2026-08-01T00:00:01Z',
}

describe('DataExchangePage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(fetchAll).mockResolvedValue([])
    vi.mocked(apiClient.get).mockImplementation(async (path: string) => {
      if (path.includes('mapping-options')) {
        return {
          data: [
            { value: 'equipment_id', label: 'Equipment ID', group: 'Core fields' },
            { value: 'name', label: 'Name', group: 'Core fields' },
            { value: '__ignore__', label: 'Do not import', group: 'Other' },
          ],
        }
      }
      if (path.includes('field-options')) {
        return {
          data: [
            { value: 'equipment_id', label: 'Equipment ID', group: 'Core fields' },
            { value: 'name', label: 'Name', group: 'Core fields' },
          ],
        }
      }
      if (path.includes('/imports/')) {
        return { data: { count: 1, next: null, previous: null, results: [importJob] } }
      }
      return { data: { count: 1, next: null, previous: null, results: [exportJob] } }
    })
  })

  it('opens a preview-ready import and shows column mapping', async () => {
    render(<DataExchangePage initialTab="import" />)

    fireEvent.click(await screen.findByText('equipment.csv'))

    expect(await screen.findByText('2. Review equipment.csv')).toBeInTheDocument()
    expect(screen.getByLabelText('Map Equipment ID')).toBeInTheDocument()
    expect(screen.getByText('1 rows detected')).toBeInTheDocument()
  })

  it('creates a filtered export from the export tab', async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: exportJob })
    render(<DataExchangePage initialTab="export" />)

    const button = await screen.findByRole('button', { name: /Generate export/ })
    fireEvent.click(button)

    await waitFor(() =>
      expect(apiClient.post).toHaveBeenCalledWith(
        '/data-exchange/exports/',
        expect.objectContaining({ file_format: 'xlsx' }),
      ),
    )
    expect(screen.getByText('3')).toBeInTheDocument()
  })
})
