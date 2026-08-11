import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient } from '../api/client'
import { LoginPage } from './LoginPage'

const login = vi.fn()

vi.mock('../api/client', () => ({
  apiClient: { post: vi.fn() },
  getApiErrorMessage: () => 'Request failed.',
}))

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({ login }),
}))

describe('LoginPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows the demo credentials and submits a new account registration', async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: { requires_approval: true } })
    render(<LoginPage />)

    expect(screen.getByText('admin@lab.local')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Create a new account' }))
    const dialog = screen.getByRole('dialog')
    fireEvent.change(within(dialog).getByLabelText('Email address', { selector: 'input' }), {
      target: { value: 'new.user@example.com' },
    })
    fireEvent.change(within(dialog).getByLabelText('Password', { selector: 'input' }), {
      target: { value: 'StrongPass123!' },
    })
    fireEvent.change(within(dialog).getByLabelText('Confirm password', { selector: 'input' }), {
      target: { value: 'StrongPass123!' },
    })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Create account' }))

    await waitFor(() => {
      expect(apiClient.post).toHaveBeenCalledWith(
        '/auth/register/',
        expect.objectContaining({ email: 'new.user@example.com' }),
      )
    })
  })
})
