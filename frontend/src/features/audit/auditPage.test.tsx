import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '../../api/client'
import AuditPage from '../../pages/AuditPage'
import { pageOf } from './words'

vi.mock('../../api/session', () => ({
  useSession: () => ({ me: { userId: 'u1' }, sessionKey: 0 }),
}))

const entry = {
  time: '2026-12-10T09:00:00Z',
  actorId: 'u1',
  actorName: 'Asha Rao',
  action: 'approval-approved',
  area: 'approvals',
  caseId: 'c1',
  subject: { name: 'DF-1', kind: 'case', id: 'c1' },
  outcome: 'success',
}
const people = [
  { userId: 'u1', name: 'Asha Rao' },
  { userId: 'u2', name: 'ravi@a.test' },
]
const page = () =>
  render(
    <MemoryRouter>
      <AuditPage />
    </MemoryRouter>,
  )

describe('audit log page', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('names the record and the person, and loads older entries', async () => {
    const older = [
      { ...entry, actorId: '', actorName: null, action: 'sign-up', subject: null },
      { ...entry, actorId: 'u2', actorName: 'ravi@a.test', outcome: 'refused' },
    ]
    const get = vi
      .spyOn(api, 'get')
      .mockImplementation(async (path: string) =>
        path.includes('cursor')
          ? { items: older, nextCursor: null, people }
          : { items: [entry], nextCursor: 'next', people },
      )
    page()
    expect(await screen.findByRole('link', { name: 'DF-1' })).toHaveAttribute('href', '/cases/c1')
    expect(screen.getByTestId('audit-row')).toHaveTextContent('approval approved')
    expect(screen.getByTestId('audit-row')).toHaveTextContent('You')
    await userEvent.click(screen.getByRole('button', { name: 'Show older entries' }))
    await waitFor(() => expect(screen.getAllByTestId('audit-row')).toHaveLength(3))
    const rows = screen.getAllByTestId('audit-row')
    expect(rows[1]).toHaveTextContent('System')
    expect(rows[2]).toHaveTextContent('ravi@a.test')
    expect(rows[2]).toHaveTextContent('refused')
    expect(get).toHaveBeenCalledWith('/v1/audit-log?cursor=next')
  })

  it('narrows by part of the business and by person', async () => {
    const get = vi.spyOn(api, 'get').mockImplementation(async (path: string) => ({
      items: path.includes('area') ? [] : [entry],
      nextCursor: null,
      people,
    }))
    page()
    await screen.findByTestId('audit-row')
    await userEvent.selectOptions(screen.getByTestId('audit-person'), 'ravi@a.test')
    await waitFor(() => expect(get).toHaveBeenLastCalledWith('/v1/audit-log?actorId=u2'))
    await userEvent.selectOptions(screen.getByTestId('audit-area'), 'Procurement')
    expect(await screen.findByText('Nothing matches.')).toBeInTheDocument()
    expect(get).toHaveBeenLastCalledWith('/v1/audit-log?area=procurement&actorId=u2')
  })

  it('says why when the backend refuses', async () => {
    vi.spyOn(api, 'get').mockRejectedValue(
      new ApiError(403, 'forbidden', 'You do not have permission to do that.'),
    )
    page()
    expect(await screen.findByText(/do not have permission/)).toBeInTheDocument()
    expect(screen.queryByTestId('audit-row')).not.toBeInTheDocument()
  })

  it('leaves a record without a page unlinked', () => {
    expect(pageOf({ name: 'Zenith', kind: 'buyer', id: 'b1' })).toBeUndefined()
    expect(pageOf({ name: 'Rods', kind: 'purchase', id: 'p1' })).toBe('/procurement/p1')
  })
})
