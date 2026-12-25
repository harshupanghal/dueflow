import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../../api/session'
import type { CasePayments, CaseSummary } from '../../api/types'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import { PaymentsPanel } from './PaymentsPanel'

afterEach(() => vi.unstubAllGlobals())

const partPaid: CasePayments = {
  caseId: 'c1',
  status: 'part-paid',
  invoiceTotal: '1180.00',
  received: '1062.00',
  adjusted: '0.00',
  outstanding: '118.00',
  payments: [],
  adjustments: [],
}
const settled: CasePayments = {
  ...partPaid,
  status: 'settled',
  adjusted: '118.00',
  outstanding: '0.00',
  adjustments: [
    {
      adjustmentId: 'a1',
      kind: 'tds',
      amount: '118.00',
      date: '2026-02-10',
      reference: 'Q4',
      note: null,
    },
  ],
}

/** A backend that holds one payments view, changed by a successful save or removal. */
function view(start: CasePayments, save?: () => Response) {
  let current = start
  const onChanged = vi.fn()
  const api = mockApi({
    'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no'),
    'GET /v1/cases/c1/payments': () => jsonResponse(current),
    'POST /v1/cases/c1/adjustments': () => {
      if (save) return save()
      current = settled
      return jsonResponse(settled, 201)
    },
    'DELETE /v1/cases/c1/adjustments/a1': () => {
      current = partPaid
      return jsonResponse(partPaid)
    },
  })
  render(
    <MemoryRouter>
      <SessionProvider>
        <PaymentsPanel
          caseData={{ caseId: 'c1', contentVersion: 1 } as CaseSummary}
          onChanged={onChanged}
        />
      </SessionProvider>
    </MemoryRouter>,
  )
  return { ...api, onChanged }
}

async function fill() {
  const user = userEvent.setup()
  await user.click(await screen.findByTestId('adjustment-add'))
  expect(screen.getByTestId('adjustment-save')).toBeDisabled()
  await user.selectOptions(screen.getByTestId('adjustment-kind'), 'tds')
  await user.type(screen.getByTestId('adjustment-amount'), '118')
  fireEvent.change(screen.getByTestId('adjustment-date'), { target: { value: '2026-02-10' } })
  await user.click(screen.getByTestId('adjustment-save'))
  return user
}

describe('credit notes and deductions', () => {
  it('records TDS and shows the case as settled', async () => {
    const { calls, onChanged } = view(partPaid)
    await fill()
    expect(await screen.findByTestId('adjustment-row')).toHaveTextContent('TDS')
    expect(screen.getByTestId('payment-status')).toHaveTextContent('Settled with deductions')
    expect(screen.getByTestId('payment-adjusted')).toHaveTextContent('118.00')
    const post = calls.find((c) => c.method === 'POST')
    expect(JSON.parse(String(post?.init.body))).toEqual({
      kind: 'tds',
      amount: '118',
      date: '2026-02-10',
    })
    expect(onChanged).toHaveBeenCalledOnce()
  })

  it('keeps what was typed when the backend refuses it', async () => {
    const { onChanged } = view(partPaid, () =>
      errorResponse(422, 'validation_failed', 'Enter a date that is not in the future.', {
        fields: ['date'],
      }),
    )
    await fill()
    expect(await screen.findByTestId('error-message')).toHaveTextContent('not in the future')
    expect(screen.getByTestId('adjustment-amount')).toHaveValue('118')
    expect(onChanged).not.toHaveBeenCalled()
  })

  it('asks before removing an entry, then shows what is due again', async () => {
    const { calls } = view(settled)
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Remove TDS of 118.00' }))
    const dialog = screen.getByRole('dialog')
    expect(dialog).toHaveTextContent('TDS of 118.00 will no longer reduce what is due')
    expect(calls.some((c) => c.method === 'DELETE')).toBe(false)
    await user.click(within(dialog).getByRole('button', { name: 'Remove' }))
    expect(await screen.findByTestId('adjustments-empty')).toBeInTheDocument()
    expect(screen.getByTestId('payment-outstanding')).toHaveTextContent('Outstanding 118.00')
  })
})
