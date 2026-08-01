import { render, screen } from '@testing-library/react'

import { PhaseOneOverview } from './PhaseOneOverview'

describe('PhaseOneOverview', () => {
  it('presents the completed realtime phase and delivery path', () => {
    render(<PhaseOneOverview />)

    expect(
      screen.getByRole('heading', {
        name: /live laboratory operations are ready/i,
      }),
    ).toBeInTheDocument()
    expect(screen.getByText('Realtime ready')).toBeInTheDocument()
    expect(screen.getByText(/Phase 5 - Dashboard, realtime/)).toBeInTheDocument()
  })
})
