import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import PaymentStatementPage from '../../pages/PaymentStatementPage'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import type { PaymentTransaction } from './types'

const STATEMENT = {
  statementId: 's1',
  originalName: 'statement.csv',
  rowCount: 1,
  uploadedAt: '2026-12-21T09:00:00Z',
  counts: { matched: 0, 'amount-mismatch': 0, unmatched: 0, ambiguous: 1 },
}

function ambiguousTxn(): PaymentTransaction {
  return {
    transactionId: 't1',
    lineRef: '1',
    date: '2026-01-05',
    amount: '500.00',
    direction: 'credit' as const,
    reference: 'INV-100 settlement',
    match: {
      status: 'ambiguous' as const,
      caseId: null,
      comparedValues: {
        transactionAmount: '500.00',
        candidateCount: '2',
        candidateCases: 'C-000001,C-000002',
        candidateCaseIds: 'c1,c2',
      },
      resolvedBy: null,
      resolvedAt: null,
    },
  }
}

const page = () =>
  render(
    <MemoryRouter initialEntries={['/payments/s1']}>
      <Routes>
        <Route path="/payments/:statementId" element={<PaymentStatementPage />} />
      </Routes>
    </MemoryRouter>,
  )

describe('payment statement page', () => {
  it('resolves an ambiguous transaction by clicking a candidate case', async () => {
    let txn = ambiguousTxn()
    mockApi({
      'GET /v1/payments/statements/s1': () => jsonResponse({ ...STATEMENT, transactions: [txn] }),
      'PUT /v1/payments/transactions/t1/match': () => {
        txn = {
          ...txn,
          match: {
            status: 'matched',
            caseId: 'c1',
            comparedValues: { transactionAmount: '500.00', invoiceTotal: '500.00' },
            resolvedBy: 'u1',
            resolvedAt: '2026-12-21T10:00:00Z',
          },
        }
        return jsonResponse(txn)
      },
    })
    page()
    expect(await screen.findByText('C-000001')).toBeInTheDocument()
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'C-000001' }))
    await waitFor(() => expect(screen.getByTestId('transaction-row')).toHaveTextContent('matched'))
    expect(screen.getByRole('button', { name: 'Clear match' })).toBeInTheDocument()
  })

  it('assigns a case through the picker search', async () => {
    const txn = {
      ...ambiguousTxn(),
      match: {
        status: 'unmatched' as const,
        caseId: null,
        comparedValues: { transactionAmount: '500.00' },
        resolvedBy: null,
        resolvedAt: null,
      },
    }
    mockApi({
      'GET /v1/payments/statements/s1': () => jsonResponse({ ...STATEMENT, transactions: [txn] }),
      'GET /v1/cases': () =>
        jsonResponse({
          items: [{ caseId: 'c9', caseNumber: 'C-000009', invoiceNumber: 'INV-900' }],
        }),
      'PUT /v1/payments/transactions/t1/match': () =>
        jsonResponse({
          ...txn,
          match: {
            status: 'matched',
            caseId: 'c9',
            comparedValues: { transactionAmount: '500.00', invoiceTotal: '500.00' },
            resolvedBy: 'u1',
            resolvedAt: '2026-12-21T10:00:00Z',
          },
        }),
    })
    page()
    const user = userEvent.setup()
    await user.click(await screen.findByTestId('resolve-toggle-t1'))
    await user.type(screen.getByTestId('case-picker-search'), 'INV-900')
    await user.click(await screen.findByText('C-000009'))
    await waitFor(() => expect(screen.getByTestId('transaction-row')).toHaveTextContent('matched'))
  })

  it('clears an existing match', async () => {
    const txn = {
      ...ambiguousTxn(),
      match: {
        status: 'matched' as const,
        caseId: 'c1',
        comparedValues: { transactionAmount: '500.00', invoiceTotal: '500.00' },
        resolvedBy: 'u1',
        resolvedAt: '2026-12-21T09:30:00Z',
      },
    }
    mockApi({
      'GET /v1/payments/statements/s1': () => jsonResponse({ ...STATEMENT, transactions: [txn] }),
      'PUT /v1/payments/transactions/t1/match': () =>
        jsonResponse({
          ...txn,
          match: {
            status: 'unmatched',
            caseId: null,
            comparedValues: { transactionAmount: '500.00' },
            resolvedBy: 'u1',
            resolvedAt: '2026-12-21T10:00:00Z',
          },
        }),
    })
    page()
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Clear match' }))
    await waitFor(() =>
      expect(screen.getByTestId('transaction-row')).toHaveTextContent('unmatched'),
    )
  })

  it('shows the error when the backend refuses the resolution', async () => {
    const txn = ambiguousTxn()
    mockApi({
      'GET /v1/payments/statements/s1': () => jsonResponse({ ...STATEMENT, transactions: [txn] }),
      'PUT /v1/payments/transactions/t1/match': () =>
        errorResponse(404, 'not_found', 'The case was not found.'),
    })
    page()
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'C-000001' }))
    expect(await screen.findByText(/could not find/)).toBeInTheDocument()
  })
})
