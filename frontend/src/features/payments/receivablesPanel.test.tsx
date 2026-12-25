import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../../api/session'
import type { Receivables } from '../../api/types'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import { ReceivablesPanel } from './ReceivablesPanel'

afterEach(() => vi.unstubAllGlobals())

const signedOut = { 'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no') }

const data: Receivables = {
  today: '2026-03-01',
  summary: {
    invoiced: '1750.00',
    received: '650.00',
    adjusted: '0.00',
    outstanding: '1100.00',
    overpaid: '0.00',
    unagedOutstanding: '0.00',
    outstandingByAge: { '0-30': '500.00', '31-60': '600.00', '61-90': '0.00', '90+': '0.00' },
    counts: { unpaid: 1, 'part-paid': 1, paid: 1, settled: 0, overpaid: 0, 'total-unknown': 0 },
  },
  items: [
    {
      caseId: 'c1',
      caseNumber: 'C-0001',
      buyerName: 'Sharma Distributors',
      invoiceNumber: 'INV-1',
      invoiceDate: '2026-01-15',
      invoiceTotal: '1000.00',
      received: '380.00',
      adjusted: '20.00',
      outstanding: '600.00',
      status: 'part-paid',
      ageDays: 45,
      ageBucket: '31-60',
    },
  ],
}

function view(handler: (path: string) => Response) {
  const api = mockApi({
    ...signedOut,
    'GET /v1/payments/receivables': (call) => handler(call.path),
  })
  render(
    <MemoryRouter>
      <SessionProvider>
        <ReceivablesPanel />
      </SessionProvider>
    </MemoryRouter>,
  )
  return api
}

describe('receivables panel', () => {
  it('shows the totals, the ageing and each case oldest first', async () => {
    view(() => jsonResponse(data))
    expect(await screen.findByTestId('receivables-outstanding')).toHaveTextContent('1,100.00')
    expect(screen.getByTestId('receivables-ageing')).toHaveTextContent('31–60 days600.00')
    const [row] = screen.getAllByTestId('receivable-row')
    expect(row).toHaveTextContent('Sharma Distributors')
    expect(row).toHaveTextContent('Part paid')
    expect(row).toHaveTextContent('45')
    expect(within(row).getByText('and 20.00 deducted')).toBeInTheDocument()
    expect(screen.getByTestId('receivables-adjusted')).toHaveTextContent('0.00')
    expect(within(row).getByRole('link', { name: 'C-0001' })).toHaveAttribute('href', '/cases/c1')
  })

  it('asks the backend for one status when a filter is chosen', async () => {
    const { calls } = view((path) =>
      jsonResponse(path.includes('status=unpaid') ? { ...data, items: [] } : data),
    )
    await screen.findByTestId('receivable-row')
    await userEvent.setup().click(screen.getByTestId('receivables-filter-unpaid'))
    expect(await screen.findByTestId('receivables-empty')).toHaveTextContent(
      'No case has this payment status.',
    )
    expect(calls.map((c) => c.path)).toContain('/v1/payments/receivables?status=unpaid')
    // The totals and the filters stay, so the person can choose another status.
    expect(screen.getByTestId('receivables-outstanding')).toBeInTheDocument()
    expect(screen.getByTestId('receivables-filter-paid')).toBeInTheDocument()
  })

  it('explains money owed on cases with no invoice date', async () => {
    view(() => jsonResponse({ ...data, summary: { ...data.summary, unagedOutstanding: '300.00' } }))
    expect(
      await screen.findByText(/300.00 is owed on cases with no confirmed invoice date/),
    ).toBeInTheDocument()
  })

  it('offers Retry when loading fails', async () => {
    let calls = 0
    view(() => (++calls === 1 ? errorResponse(500, 'server_error', 'boom') : jsonResponse(data)))
    await userEvent.setup().click(await screen.findByRole('button', { name: /retry/i }))
    expect(await screen.findByTestId('receivables-outstanding')).toBeInTheDocument()
  })
})
