import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { SessionProvider } from '../../api/session'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import PaymentsPage from '../../pages/PaymentsPage'

const page = () =>
  render(
    <MemoryRouter>
      <SessionProvider>
        <PaymentsPage />
      </SessionProvider>
    </MemoryRouter>,
  )

describe('payments page', () => {
  it('shows an empty state with nothing uploaded yet', async () => {
    mockApi({ 'GET /v1/payments/statements': () => jsonResponse({ items: [] }) })
    page()
    expect(await screen.findByTestId('payments-empty')).toBeInTheDocument()
  })

  it('uploads a statement and then shows it in the table with its reconciliation counts', async () => {
    const statement = {
      statementId: 's1',
      originalName: 'statement.csv',
      rowCount: 2,
      uploadedAt: '2026-12-21T09:00:00Z',
      counts: { matched: 1, 'amount-mismatch': 0, unmatched: 1, ambiguous: 0 },
    }
    let uploaded = false
    const { calls } = mockApi({
      'GET /v1/payments/statements': () => jsonResponse({ items: uploaded ? [statement] : [] }),
      'POST /v1/payments/statements': () => {
        uploaded = true
        return jsonResponse({ statementId: 's1', rowCount: 2, counts: statement.counts }, 201)
      },
    })
    page()
    expect(await screen.findByTestId('payments-empty')).toBeInTheDocument()
    const user = userEvent.setup()
    const file = new File(['Date,Debit,Credit\n2026-01-01,,1.00'], 'statement.csv', {
      type: 'text/csv',
    })
    await user.upload(screen.getByTestId('upload-statement-input'), file)
    await user.click(screen.getByTestId('upload-statement-button'))
    expect(await screen.findByTestId('statement-row')).toHaveTextContent('statement.csv')
    expect(screen.getByTestId('statement-row')).toHaveTextContent('Matched: 1')
    const uploadCall = calls.find((c) => c.method === 'POST')
    expect(uploadCall).toBeDefined()
    const form = uploadCall!.init.body as FormData
    expect((form.get('file') as File).name).toBe('statement.csv')
  })

  it('shows the error when the backend refuses the file', async () => {
    mockApi({
      'GET /v1/payments/statements': () => jsonResponse({ items: [] }),
      'POST /v1/payments/statements': () =>
        errorResponse(422, 'validation_failed', 'The file is not a recognised bank-statement CSV.'),
    })
    page()
    expect(await screen.findByTestId('payments-empty')).toBeInTheDocument()
    const user = userEvent.setup()
    const file = new File(['not a statement'], 'notes.txt', { type: 'text/plain' })
    await user.upload(screen.getByTestId('upload-statement-input'), file)
    await user.click(screen.getByTestId('upload-statement-button'))
    expect(await screen.findByText(/not a recognised bank-statement CSV/)).toBeInTheDocument()
    expect(screen.getByTestId('payments-empty')).toBeInTheDocument()
  })
})
