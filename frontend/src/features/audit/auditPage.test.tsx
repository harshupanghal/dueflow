import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '../../api/client'
import AuditPage from '../../pages/AuditPage'

vi.mock('../../api/session', () => ({ useSession: () => ({ me: { userId: 'u1' } }) }))

const entry = {
  time: '2026-12-10T09:00:00Z',
  actorId: 'u1',
  action: 'approval-approved',
  caseId: 'c1',
  outcome: 'success',
}
const page = () =>
  render(
    <MemoryRouter>
      <AuditPage />
    </MemoryRouter>,
  )

describe('audit log page', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('shows entries with the case number and loads older ones', async () => {
    const get = vi.spyOn(api, 'get').mockImplementation(async (path: string) => {
      if (path === '/v1/cases') return { items: [{ caseId: 'c1', caseNumber: 'DF-1' }] }
      if (path.includes('cursor')) {
        return { items: [{ ...entry, actorId: '', action: 'sign-up' }], nextCursor: null }
      }
      return { items: [entry], nextCursor: 'next' }
    })
    page()
    expect(await screen.findByRole('link', { name: 'DF-1' })).toBeInTheDocument()
    expect(screen.getByTestId('audit-row')).toHaveTextContent('approval approved')
    expect(screen.getByTestId('audit-row')).toHaveTextContent('You')
    fireEvent.click(screen.getByRole('button', { name: 'Show older entries' }))
    await waitFor(() => expect(screen.getAllByTestId('audit-row')).toHaveLength(2))
    expect(get).toHaveBeenCalledWith('/v1/audit-log?cursor=next')
  })

  it('says why when the backend refuses', async () => {
    vi.spyOn(api, 'get').mockRejectedValue(
      new ApiError(403, 'forbidden', 'You do not have permission to do that.'),
    )
    page()
    expect(await screen.findByText(/do not have permission/)).toBeInTheDocument()
    expect(screen.queryByTestId('audit-row')).not.toBeInTheDocument()
  })
})
