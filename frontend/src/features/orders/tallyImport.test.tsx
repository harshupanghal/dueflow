import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import { TallyImport } from './TallyImport'
import type { TallyOrder } from './types'

vi.mock('../../api/session', () => ({ useSession: () => ({ sessionKey: 0 }) }))
afterEach(() => vi.unstubAllGlobals())

const order = (over: Partial<TallyOrder>): TallyOrder => ({
  party: 'Zenith',
  buyerId: 'b1',
  reference: 'Z-1',
  orderedOn: '2026-01-05',
  dueOn: '2026-01-15',
  lines: [{ item: 'GEAR-1', unit: 'nos', quantity: '40' }],
  alreadyAdded: false,
  problem: null,
  ...over,
})
const ORDERS = [
  order({}),
  order({ reference: 'Z-0', alreadyAdded: true }),
  order({ party: 'Globex', buyerId: null, reference: 'G-1', dueOn: null }),
  order({ party: 'GLOBEX', buyerId: null, reference: 'G-2' }),
  order({ reference: 'Z-9', lines: [], problem: 'It has no items.' }),
]

function open(add: (call: { init: RequestInit }) => Response) {
  const api = mockApi({
    'GET /v1/buyers': () => jsonResponse({ items: [{ buyerId: 'b1', name: 'Zenith' }] }),
    'POST /v1/buyers': () => jsonResponse({ buyerId: 'b2', name: 'Globex' }, 201),
    'POST /v1/orders/tally-drafts': () => jsonResponse({ fileName: 'DayBook.xml', orders: ORDERS }),
    'POST /v1/orders': add,
  })
  const onAdded = vi.fn()
  render(<TallyImport onAdded={onAdded} onClose={() => undefined} />)
  fireEvent.change(screen.getByTestId('tally-file'), {
    target: { files: [new File(['<ENVELOPE/>'], 'DayBook.xml')] },
  })
  return { ...api, onAdded }
}

it('adds the chosen orders, with one new buyer for two of its orders', async () => {
  const { calls, onAdded } = open((call) =>
    (call.init.body as FormData).get('reference') === 'G-2'
      ? errorResponse(409, 'conflict', 'Already there.')
      : jsonResponse({}, 201),
  )
  const rows = await screen.findAllByTestId('tally-order')
  expect(rows[1]).toHaveTextContent('Already added.')
  expect(rows[2]).toHaveTextContent('promised by no single date')
  expect(rows[4]).toHaveTextContent('It has no items.')
  expect(within(rows[4]).getByRole('checkbox')).toBeDisabled()
  expect(within(rows[0]).queryByTestId('tally-buyer')).not.toBeInTheDocument()

  expect(screen.getByTestId('tally-add')).toHaveTextContent('Add 3 orders')
  fireEvent.click(screen.getByTestId('tally-add'))
  await waitFor(() => expect(onAdded).toHaveBeenCalledOnce())
  expect(screen.getAllByTestId('tally-order')[0]).toHaveTextContent('Added.')
  expect(screen.getAllByTestId('tally-order')[3]).toHaveTextContent('Already there.')
  const sent = calls.filter((c) => c.method === 'POST' && c.path === '/v1/orders')
  expect(sent.map((c) => (c.init.body as FormData).get('buyerId'))).toEqual(['b1', 'b2', 'b2'])
  expect((sent[1].init.body as FormData).get('dueOn')).toBe('')
  expect(calls.filter((c) => c.method === 'POST' && c.path === '/v1/buyers')).toHaveLength(1)
})

it('adds only what is chosen, for the buyer that is chosen', async () => {
  const { calls, onAdded } = open(() => jsonResponse({}, 201))
  await screen.findAllByTestId('tally-order')
  await screen.findAllByRole('option', { name: 'Zenith' })
  const boxes = screen.getAllByRole('checkbox')
  fireEvent.click(boxes[0])
  fireEvent.click(boxes[3])
  fireEvent.change(screen.getAllByTestId('tally-buyer')[0], { target: { value: 'b1' } })
  fireEvent.click(screen.getByTestId('tally-add'))
  await waitFor(() => expect(onAdded).toHaveBeenCalledOnce())
  const sent = calls.filter((c) => c.method === 'POST')
  expect(sent.map((c) => c.path)).toEqual(['/v1/orders/tally-drafts', '/v1/orders'])
  expect((sent[1].init.body as FormData).get('buyerId')).toBe('b1')
})

it('shows the orders Tally itself sent when asked to', async () => {
  mockApi({
    'GET /v1/buyers': () => jsonResponse({ items: [] }),
    'GET /v1/connections/tally/sent': () =>
      jsonResponse({ stock: null, orders: { receivedAt: '2026-12-28T05:00:00Z', rowCount: 5 } }),
    'POST /v1/connections/tally/orders/drafts': () =>
      jsonResponse({ fileName: 'Tally', orders: ORDERS }),
  })
  render(<TallyImport onAdded={vi.fn()} onClose={() => undefined} />)
  expect(await screen.findByTestId('tally-sent')).toHaveTextContent(
    'Tally sent 5 sales orders on 28 December 2026.',
  )
  expect(screen.queryByTestId('tally-order')).not.toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Show them' }))
  expect(await screen.findAllByTestId('tally-order')).toHaveLength(5)
})
