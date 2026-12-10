import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApprovalQueue } from '../approvals/ApprovalQueue'
import { jsonResponse, mockApi } from '../../test/mockApi'
import { CaseList } from './CaseList'

afterEach(() => vi.unstubAllGlobals())

const row = (n: number) => ({
  caseId: `c${n}`,
  caseNumber: `C-000${n}`,
  poReference: 'PO',
  state: 'new',
})

describe('case list', () => {
  it('loads more, and starts again from the first page when searched', async () => {
    const { calls } = mockApi({
      'GET /v1/cases': (call) =>
        jsonResponse(
          call.path.includes('cursor=')
            ? { items: [row(2)], nextCursor: null }
            : call.path.includes('q=zz')
              ? { items: [], nextCursor: null }
              : { items: [row(1)], nextCursor: 'next' },
        ),
    })
    render(
      <MemoryRouter>
        <CaseList buyers={[]} />
      </MemoryRouter>,
    )
    await userEvent.click(await screen.findByTestId('cases-more'))
    expect(await screen.findByTestId('case-item-C-0002')).toBeInTheDocument()
    expect(screen.getByTestId('case-item-C-0001')).toBeInTheDocument()
    await userEvent.type(screen.getByTestId('case-search'), 'zz')
    await waitFor(() =>
      expect(screen.getByTestId('cases-empty')).toHaveTextContent('No cases match'),
    )
    expect(calls.at(-1)!.path).toBe('/v1/cases?q=zz')
  })
})

describe('approval queue', () => {
  it('links each waiting message to its case', async () => {
    mockApi({
      'GET /v1/approvals': () =>
        jsonResponse({
          items: [
            {
              approvalId: 'a1',
              caseId: 'c1',
              caseNumber: 'C-0001',
              buyerName: 'Acme',
              requestedAt: '2026-12-10T10:00:00Z',
            },
          ],
        }),
    })
    render(
      <MemoryRouter>
        <ApprovalQueue />
      </MemoryRouter>,
    )
    expect(await screen.findByTestId('approval-item-C-0001')).toHaveAttribute('href', '/cases/c1')
  })
})
