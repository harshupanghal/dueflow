import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { SessionProvider } from '../../api/session'
import PaymentStatementPage from '../../pages/PaymentStatementPage'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import type { PaymentTransaction } from './types'

const STATEMENT = {
  statementId: 's1',
  originalName: 'statement.csv',
  rowCount: 1,
  uploadedAt: '2026-12-21T09:00:00Z',
  counts: { matched: 0, 'amount-mismatch': 0, unmatched: 0, ambiguous: 1, split: 0 },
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
      <SessionProvider>
        <Routes>
          <Route path="/payments/:statementId" element={<PaymentStatementPage />} />
        </Routes>
      </SessionProvider>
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
    await waitFor(() => expect(screen.getByTestId('transaction-row')).toHaveTextContent('Matched'))
    expect(screen.getByRole('button', { name: 'Clear match' })).toBeInTheDocument()
  })

  it('says when invoices changed since, and matches again when asked', async () => {
    const matched = {
      ...ambiguousTxn(),
      match: {
        ...ambiguousTxn().match,
        status: 'matched' as const,
        caseId: 'c1',
        comparedValues: { transactionAmount: '500.00', invoiceTotal: '500.00' },
      },
    }
    mockApi({
      'GET /v1/payments/statements/s1': () =>
        jsonResponse({ ...STATEMENT, outdated: 1, transactions: [ambiguousTxn()] }),
      'POST /v1/payments/statements/s1/recheck': () =>
        jsonResponse({ ...STATEMENT, outdated: 0, transactions: [matched] }),
    })
    page()
    expect(await screen.findByTestId('matches-outdated')).toHaveTextContent(
      '1 receipt would be matched differently now',
    )
    await userEvent.click(screen.getByRole('button', { name: 'Match again' }))
    await waitFor(() => expect(screen.getByTestId('transaction-row')).toHaveTextContent('Matched'))
    expect(screen.queryByTestId('matches-outdated')).toBeNull()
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
    await waitFor(() => expect(screen.getByTestId('transaction-row')).toHaveTextContent('Matched'))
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
      expect(screen.getByTestId('transaction-row')).toHaveTextContent('No case yet'),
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

  it('splits a receipt across the cases the bank reference named', async () => {
    const { calls } = mockApi({
      'GET /v1/payments/statements/s1': () =>
        jsonResponse({ ...STATEMENT, transactions: [ambiguousTxn()] }),
      'GET /v1/cases/c1/payments': () => jsonResponse({ outstanding: '300.00' }),
      'GET /v1/cases/c2/payments': () => jsonResponse({ outstanding: null }),
      'PUT /v1/payments/transactions/t1/allocations': () =>
        jsonResponse({
          ...ambiguousTxn(),
          match: {
            status: 'split',
            caseId: null,
            comparedValues: { transactionAmount: '500.00', unallocated: '50.00' },
            allocations: [
              { caseId: 'c1', caseNumber: 'C-000001', amount: '300.00' },
              { caseId: 'c2', caseNumber: 'C-000002', amount: '150.00' },
            ],
            unallocated: '50.00',
            resolvedBy: 'u1',
            resolvedAt: '2026-12-21T10:00:00Z',
          },
        }),
    })
    page()
    const user = userEvent.setup()
    await user.click(await screen.findByTestId('split-toggle-t1'))
    expect(await screen.findByText('300.00 is due on this case')).toBeInTheDocument()
    expect(screen.getByText('Invoice total not confirmed')).toBeInTheDocument()
    await user.type(screen.getByTestId('split-amount-c1'), '300')
    expect(screen.getByTestId('split-save')).toBeDisabled() // every case needs an amount
    await user.type(screen.getByTestId('split-amount-c2'), '150')
    await user.click(screen.getByTestId('split-save'))
    expect(await screen.findByTestId('split-shares')).toHaveTextContent(
      'C-000001 300.00C-000002 150.00Not allocated: 50.00',
    )
    expect(screen.queryByTestId('split-form')).not.toBeInTheDocument()
    const put = calls.find((c) => c.path.endsWith('/allocations'))
    expect(JSON.parse(String(put?.init.body))).toEqual({
      allocations: [
        { caseId: 'c1', amount: '300' },
        { caseId: 'c2', amount: '150' },
      ],
    })
  })

  it('keeps the split open with its amounts when the backend refuses it', async () => {
    mockApi({
      'GET /v1/payments/statements/s1': () =>
        jsonResponse({ ...STATEMENT, transactions: [ambiguousTxn()] }),
      'PUT /v1/payments/transactions/t1/allocations': () =>
        errorResponse(422, 'validation_failed', 'The parts add up to more than was received.'),
    })
    page()
    const user = userEvent.setup()
    await user.click(await screen.findByTestId('split-toggle-t1'))
    await user.click(screen.getByRole('button', { name: 'Leave out C-000002' }))
    await user.type(screen.getByTestId('split-amount-c1'), '900')
    await user.click(screen.getByTestId('split-save'))
    expect(await screen.findByText('The parts add up to more than was received.')).toBeVisible()
    expect(screen.getByTestId('split-amount-c1')).toHaveValue('900')
  })
})
