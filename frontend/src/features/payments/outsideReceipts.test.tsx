import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { jsonResponse, mockApi } from '../../test/mockApi'
import { OutsideReceipts } from './OutsideReceipts'

vi.mock('../../api/session', () => ({ useSession: () => ({ sessionKey: 0 }) }))
afterEach(() => vi.unstubAllGlobals())

const receipt = (n: number, state: string, direction = 'credit') => ({
  receiptId: `razorpay:pay_${n}`,
  date: '2026-11-05',
  amount: `${n}000.00`,
  direction,
  party: n === 1 ? 'Kaveri' : '',
  reference: `INV-${n}`,
  state,
})

it('marks what may be the same money, and adds the chosen receipts of the month', async () => {
  const path = '/v1/connections/razorpay/receipts'
  const { calls } = mockApi({
    [`GET ${path}`]: () =>
      jsonResponse({
        receipts: [receipt(1, 'new'), receipt(2, 'maybe'), receipt(3, 'added', 'debit')],
        leftOut: 2,
        complete: false,
      }),
    [`POST ${path}`]: () => jsonResponse({ statementId: 's1', rowCount: 1, counts: {} }, 201),
  })
  const onAdded = vi.fn()
  render(<OutsideReceipts kind="razorpay" monthLabel="Settled in" onAdded={onAdded} />)
  fireEvent.change(await screen.findByTestId('receipts-month'), { target: { value: '2026-11' } })
  await waitFor(() => expect(calls.at(-1)!.path).toBe(`${path}?month=2026-11`))
  const rows = await screen.findAllByTestId('receipt-item')
  expect(rows[0]).toHaveTextContent('₹1,000.00, Kaveri')
  expect(rows[1]).toHaveTextContent('may be the same money')
  expect(rows[2]).toHaveTextContent('paid back')
  expect(screen.getByRole('note')).toHaveTextContent('2 rows left out')
  const [first, second, third] = screen.getAllByRole('checkbox')
  expect(third).toBeDisabled()
  expect(second).toBeEnabled()
  fireEvent.click(first)
  fireEvent.click(screen.getByRole('button', { name: 'Add 1 receipt' }))
  await waitFor(() => expect(onAdded).toHaveBeenCalledWith('s1'))
  expect(JSON.parse(calls.find((c) => c.method === 'POST')!.init.body as string)).toEqual({
    month: '2026-11',
    receiptIds: ['razorpay:pay_1'],
  })
})
