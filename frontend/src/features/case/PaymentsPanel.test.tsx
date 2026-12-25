import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../../api/session'
import type { CasePayments, CaseSummary } from '../../api/types'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import { PaymentsPanel } from './PaymentsPanel'

afterEach(() => vi.unstubAllGlobals())

const caseData = { caseId: 'c1', contentVersion: 1 } as CaseSummary
const signedOut = { 'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no') }

function view(payments: CasePayments | (() => Response)) {
  const handler = typeof payments === 'function' ? payments : () => jsonResponse(payments)
  const api = mockApi({ ...signedOut, 'GET /v1/cases/c1/payments': handler })
  render(
    <MemoryRouter>
      <SessionProvider>
        <PaymentsPanel caseData={caseData} onChanged={() => undefined} />
      </SessionProvider>
    </MemoryRouter>,
  )
  return api
}

const base: CasePayments = {
  caseId: 'c1',
  status: 'unpaid',
  invoiceTotal: '1180.00',
  received: '0.00',
  adjusted: '0.00',
  outstanding: '1180.00',
  payments: [],
  adjustments: [],
}

describe('case payments panel', () => {
  it('shows an unpaid case and where to add a statement', async () => {
    view(base)
    expect(await screen.findByTestId('payment-status')).toHaveTextContent('Not paid yet')
    expect(screen.getByTestId('payment-outstanding')).toHaveTextContent('Outstanding 1,180.00')
    expect(screen.getByTestId('case-payments-empty')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Upload a bank statement' })).toHaveAttribute(
      'href',
      '/payments',
    )
  })

  it('lists the linked credits with their statement, for a part-paid case', async () => {
    view({
      ...base,
      status: 'part-paid',
      received: '1000.00',
      outstanding: '180.00',
      payments: [
        {
          transactionId: 't1',
          statementId: 's1',
          statementName: 'jan.csv',
          date: '2026-01-05',
          amount: '1000.00',
          splitFrom: '1500.00',
          reference: 'Part payment INV-500',
          linkedBy: 'reconciliation',
        },
      ],
    })
    expect(await screen.findByTestId('payment-status')).toHaveTextContent('Part paid')
    expect(screen.getByTestId('payment-received')).toHaveTextContent('Received 1,000.00')
    const [row] = screen.getAllByTestId('case-payment-row')
    expect(row).toHaveTextContent('Part payment INV-500')
    expect(row).toHaveTextContent('Reconciliation')
    expect(row).toHaveTextContent('of 1,500.00 received')
    expect(within(row).getByRole('link', { name: 'jan.csv' })).toHaveAttribute(
      'href',
      '/payments/s1',
    )
  })

  it('says by how much an overpaid case was overpaid', async () => {
    view({ ...base, status: 'overpaid', received: '1200.00', outstanding: '-20.00' })
    expect(await screen.findByTestId('payment-outstanding')).toHaveTextContent('Overpaid by 20.00')
  })

  it('does not guess what is due when the invoice total is not confirmed', async () => {
    view({
      ...base,
      status: 'total-unknown',
      invoiceTotal: null,
      received: '300.00',
      outstanding: null,
    })
    expect(await screen.findByTestId('payment-status')).toHaveTextContent(
      'Invoice total not confirmed',
    )
    expect(screen.queryByTestId('payment-outstanding')).not.toBeInTheDocument()
    expect(screen.getByText(/Confirm the invoice total/)).toBeInTheDocument()
  })

  it('offers Retry when loading fails', async () => {
    let calls = 0
    view(() => {
      calls += 1
      return calls === 1
        ? errorResponse(500, 'server_error', 'boom')
        : jsonResponse({ ...base, status: 'paid', received: '1180.00', outstanding: '0.00' })
    })
    await userEvent.setup().click(await screen.findByRole('button', { name: /retry/i }))
    expect(await screen.findByTestId('payment-status')).toHaveTextContent('Paid')
  })
})
