import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../../api/session'
import PurchasePage from '../../pages/PurchasePage'
import PurchasesPage from '../../pages/PurchasesPage'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import type { Delivery, Order, Purchase, Quotation, QuotedPrice, Vendor } from './types'

afterEach(() => vi.unstubAllGlobals())

const ME = { userId: 'u1', email: 'o@a.test', role: 'owner', workspaceId: 'w1', csrfToken: 'c' }

const VENDOR: Vendor = {
  vendorId: 'v1',
  name: 'Alpha',
  gst: null,
  quotationCount: 1,
  orderCount: 0,
  deliveries: { 'on-time': 0, late: 0, overdue: 0, due: 0, 'no-date': 0 },
}

const quotation = (id: string, vendorName: string, over: Partial<Quotation> = {}): Quotation => ({
  quotationId: id,
  vendorId: `v-${id}`,
  vendorName,
  reference: `Q-${id}`,
  quotedOn: '2026-01-05',
  validUntil: null,
  deliveryDays: null,
  fileName: 'quote.csv',
  goods: '100.00',
  tax: '18.00',
  freight: '0.00',
  total: '118.00',
  unknowns: [],
  missingItems: 0,
  expired: false,
  lowest: false,
  ...over,
})

const price = (quotationId: string, over: Partial<QuotedPrice> = {}): QuotedPrice => ({
  quotationId,
  quantity: '10',
  unit: 'kg',
  unitPrice: '10.00',
  taxRate: '18',
  total: '100.00',
  lowest: false,
  fileRow: 2,
  source: 'MS-10,kg,10,10.00,18',
  ...over,
})

const PURCHASE: Purchase = {
  purchaseId: 'p1',
  title: 'Steel for March',
  createdAt: '2026-01-05T10:00:00+00:00',
  today: '2026-01-06',
  quotations: [
    quotation('a', 'Alpha', { lowest: true, deliveryDays: 7 }),
    quotation('b', 'Beta', { freight: null, total: null, missingItems: 1, expired: true }),
  ],
  items: [
    {
      item: 'MS-10',
      description: 'MS rod',
      issues: [],
      prices: [price('a', { lowest: true }), price('b', { unitPrice: '12.00', taxRate: null })],
    },
    { item: 'BOLT', description: null, issues: ['not-quoted-by-all'], prices: [price('a')] },
  ],
  orders: [],
}

const DELIVERY: Delivery = {
  status: 'part-received',
  timing: 'overdue',
  expectedOn: '2026-01-17',
  completedOn: null,
  daysLate: 1,
  items: [
    { item: 'MS-10', unit: 'kg', ordered: '10', received: '4', outstanding: '6' },
    { item: 'BOLT', unit: null, ordered: '5', received: '7', outstanding: '-2' },
  ],
  receipts: [
    {
      receiptId: 'r1',
      receivedOn: '2026-01-15',
      reference: 'GRN-1',
      lines: [
        { item: 'MS-10', quantity: '4' },
        { item: 'BOLT', quantity: '7' },
      ],
    },
  ],
}

const ORDER: Order = {
  orderId: 'o1',
  quotationId: 'a',
  reference: 'PO-1',
  orderedOn: '2026-01-10',
  fileName: 'po.csv',
  lineCount: 2,
  delivery: DELIVERY,
  findings: [
    {
      kind: 'price-higher',
      item: 'MS-10',
      quoted: '10.00',
      ordered: '10.50',
      costDifference: '5.00',
      quoteRow: 2,
      orderRow: 3,
    },
    {
      kind: 'not-ordered',
      item: 'BOLT',
      quoted: null,
      ordered: null,
      costDifference: null,
      quoteRow: 3,
      orderRow: null,
    },
  ],
}

function open(path: string, handlers: Parameters<typeof mockApi>[0]) {
  const mock = mockApi({
    'GET /v1/me': () => jsonResponse(ME),
    'GET /v1/procurement/vendors': () => jsonResponse({ items: [VENDOR] }),
    ...handlers,
  })
  render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <Routes>
          <Route path="/procurement" element={<PurchasesPage />} />
          <Route path="/procurement/:purchaseId" element={<PurchasePage />} />
        </Routes>
      </SessionProvider>
    </MemoryRouter>,
  )
  return mock
}

const load = (purchase: Purchase) => ({
  'GET /v1/procurement/purchases/p1': () => jsonResponse(purchase),
})

const type = (testId: string, value: string) =>
  fireEvent.change(screen.getByTestId(testId), { target: { value } })

const attach = (testId: string) =>
  fireEvent.change(screen.getByTestId(testId), {
    target: { files: [new File(['item,qty,rate\nA,1,1'], 'lines.csv')] },
  })

describe('the purchases list', () => {
  it('starts a purchase and opens it', async () => {
    const { calls } = open('/procurement', {
      'GET /v1/procurement/purchases': () => jsonResponse({ items: [] }),
      'POST /v1/procurement/purchases': () => jsonResponse({ purchaseId: 'p1' }, 201),
      ...load({ ...PURCHASE, quotations: [], items: [] }),
    })
    expect(await screen.findByTestId('purchases-empty')).toBeInTheDocument()
    fireEvent.click(screen.getByTestId('purchase-add'))
    expect(screen.getByTestId('purchase-create')).toBeDisabled()
    type('purchase-title', 'Steel for March')
    fireEvent.click(screen.getByTestId('purchase-create'))
    expect(await screen.findByTestId('quotations-empty')).toBeInTheDocument()
    const post = calls.find((c) => c.method === 'POST')
    expect(JSON.parse(String(post?.init.body))).toEqual({ title: 'Steel for March' })
    expect(screen.queryByTestId('order-add')).not.toBeInTheDocument()
  })
})

describe('the comparison', () => {
  it('shows each price, what is missing and what is not stated', async () => {
    open('/procurement/p1', load(PURCHASE))
    const [rod, bolt] = await screen.findAllByTestId('comparison-item')
    const [alpha, beta] = within(rod!).getAllByRole('cell')
    expect(alpha).toHaveTextContent('Lowest 10.00')
    expect(alpha).toHaveTextContent('10 kg = 100.00')
    expect(beta).not.toHaveTextContent('Lowest')
    expect(beta).toHaveTextContent('GST not stated')
    expect(bolt).toHaveTextContent('Not quoted by all')
    expect(within(bolt!).getAllByRole('cell')[1]).toHaveTextContent('Not quoted')

    const total = screen.getByRole('row', { name: /^Total/ })
    expect(total).toHaveTextContent('Lowest 118.00')
    expect(total).toHaveTextContent('Not known')
    expect(total).toHaveTextContent('1 item missing')
    expect(screen.getByRole('row', { name: /^Freight/ })).toHaveTextContent('Not stated')
    expect(screen.getByRole('columnheader', { name: /Expired Beta/ })).toBeInTheDocument()
  })

  it('adds a quotation and shows the answer', async () => {
    const { calls } = open('/procurement/p1', {
      ...load({ ...PURCHASE, quotations: [], items: [] }),
      'POST /v1/procurement/purchases/p1/quotations': () => jsonResponse(PURCHASE, 201),
    })
    fireEvent.click(await screen.findByTestId('quotation-add'))
    type('quotation-vendor', 'Alpha')
    type('quotation-reference', 'Q-1')
    type('quotation-date', '2026-01-05')
    type('quotation-freight', '0')
    attach('quotation-file')
    fireEvent.submit(screen.getByTestId('quotation-form'))
    expect(await screen.findByTestId('comparison-table')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByTestId('quotation-form')).not.toBeInTheDocument())
    const body = calls.find((c) => c.method === 'POST')?.init.body as FormData
    expect(Object.fromEntries([...body].filter(([name]) => name !== 'file'))).toEqual({
      vendorName: 'Alpha',
      reference: 'Q-1',
      quotedOn: '2026-01-05',
      validUntil: '',
      freight: '0',
      deliveryDays: '',
    })
    expect(body.get('file')).toBeInstanceOf(File)
  })

  it('keeps what was typed when the file is refused', async () => {
    open('/procurement/p1', {
      ...load(PURCHASE),
      'POST /v1/procurement/purchases/p1/quotations': () =>
        errorResponse(422, 'validation_failed', 'Row 3: the unit price must be plain digits.'),
    })
    fireEvent.click(await screen.findByTestId('quotation-add'))
    type('quotation-vendor', 'Gamma')
    fireEvent.submit(screen.getByTestId('quotation-form'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('Row 3')
    expect(screen.getByTestId('quotation-vendor')).toHaveValue('Gamma')
  })

  it('removes a quotation only after a confirmation, and says why it cannot', async () => {
    const { calls } = open('/procurement/p1', {
      ...load(PURCHASE),
      'DELETE /v1/procurement/quotations/b': () =>
        errorResponse(409, 'conflict', 'A purchase order is checked against it.'),
    })
    fireEvent.click(await screen.findByRole('button', { name: 'Remove the quotation from Beta' }))
    expect(calls.some((c) => c.method === 'DELETE')).toBe(false)
    fireEvent.click(screen.getByRole('button', { name: 'Remove quotation' }))
    expect(await screen.findByText(/A purchase order is checked against it/)).toBeInTheDocument()
  })
})

describe('purchase orders', () => {
  it('lists each difference with both values and their file rows', async () => {
    open('/procurement/p1', load({ ...PURCHASE, orders: [ORDER] }))
    const order = await screen.findByTestId('order-check')
    expect(order).toHaveTextContent('2 differences')
    expect(order).toHaveTextContent('Placed 2026-01-10 on Alpha, Q-a')
    const [higher, missing] = within(order).getAllByTestId('order-finding')
    expect(higher).toHaveTextContent(
      'MS-10Unit price higher than quoted10.00file row 210.50file row 3+5.00',
    )
    expect(missing).toHaveTextContent('Quoted but not orderedListedfile row 3——')
  })

  it('checks an order against the chosen quotation', async () => {
    const matched = { ...ORDER, quotationId: 'b', findings: [] }
    const { calls } = open('/procurement/p1', {
      ...load(PURCHASE),
      'POST /v1/procurement/quotations/b/orders': () =>
        jsonResponse({ ...PURCHASE, orders: [matched] }, 201),
    })
    fireEvent.click(await screen.findByTestId('order-add'))
    type('order-quotation', 'b')
    type('order-reference', 'PO-1')
    type('order-date', '2026-01-10')
    attach('order-file')
    fireEvent.submit(screen.getByTestId('order-form'))
    expect(await screen.findByText('Matches the quotation')).toBeInTheDocument()
    const body = calls.find((c) => c.method === 'POST')?.init.body as FormData
    expect([body.get('reference'), body.get('orderedOn')]).toEqual(['PO-1', '2026-01-10'])
  })

  it('removes an order after a confirmation', async () => {
    open('/procurement/p1', {
      ...load({ ...PURCHASE, orders: [ORDER] }),
      'DELETE /v1/procurement/orders/o1': () => jsonResponse(PURCHASE),
    })
    fireEvent.click(await screen.findByRole('button', { name: 'Remove order PO-1' }))
    fireEvent.click(screen.getByRole('button', { name: 'Remove order' }))
    await waitFor(() => expect(screen.queryByTestId('order-check')).not.toBeInTheDocument())
    expect(screen.getByTestId('orders-empty')).toBeInTheDocument()
  })
})

describe('deliveries', () => {
  it('shows what arrived, what is still to come and how late it is', async () => {
    open('/procurement/p1', load({ ...PURCHASE, orders: [ORDER] }))
    const delivery = await screen.findByTestId('order-delivery')
    expect(delivery).toHaveTextContent('Overdue by 1 day')
    expect(delivery).toHaveTextContent('Expected by 2026-01-17')
    expect(screen.getByTestId('delivery-outstanding')).toHaveTextContent(
      /^Still to come: MS-10 6 kg$/,
    )
    expect(screen.getByTestId('receipt')).toHaveTextContent('2026-01-15 (GRN-1): MS-10 4, BOLT 7')
  })

  it.each([
    [{ status: 'received', timing: 'late', daysLate: 3 }, 'Delivered 3 days late'],
    [{ status: 'received', timing: 'on-time', daysLate: 0 }, 'Delivered on time'],
    [{ status: 'received', timing: 'on-time', daysLate: -1 }, 'Delivered 1 day early'],
    [{ status: 'received', timing: 'no-date', daysLate: null }, 'Delivered'],
    [{ status: 'waiting', timing: 'due', daysLate: null }, 'Not delivered yet'],
    [{ status: 'part-received', timing: 'due', daysLate: null }, 'Part delivered'],
  ] as const)('says %o as "%s"', async (timing, label) => {
    const order = { ...ORDER, delivery: { ...DELIVERY, ...timing, expectedOn: null } }
    open('/procurement/p1', load({ ...PURCHASE, orders: [order] }))
    expect(await screen.findByText(label)).toBeInTheDocument()
    expect(screen.getByText(/nothing is called late/)).toBeInTheDocument()
  })

  it('sends only the items that arrived, with nothing filled in', async () => {
    const done = { ...ORDER, delivery: { ...DELIVERY, status: 'received', timing: 'due' } } as Order
    const { calls } = open('/procurement/p1', {
      ...load({ ...PURCHASE, orders: [ORDER] }),
      'POST /v1/procurement/orders/o1/receipts': () =>
        jsonResponse({ ...PURCHASE, orders: [done] }, 201),
    })
    fireEvent.click(await screen.findByTestId('receipt-add'))
    expect(screen.getByTestId('receipt-quantity-MS-10')).toHaveValue('')
    type('receipt-date', '2026-01-18')
    expect(screen.getByTestId('receipt-save')).toBeDisabled()
    type('receipt-quantity-MS-10', '6')
    fireEvent.click(screen.getByTestId('receipt-save'))
    await waitFor(() => expect(screen.queryByTestId('receipt-form')).not.toBeInTheDocument())
    const post = calls.find((c) => c.method === 'POST')
    expect(JSON.parse(String(post?.init.body))).toEqual({
      receivedOn: '2026-01-18',
      reference: null,
      lines: [{ item: 'MS-10', quantity: '6' }],
    })
  })

  it('removes a delivery after a confirmation', async () => {
    const empty = { ...ORDER, delivery: { ...DELIVERY, status: 'waiting', receipts: [] } } as Order
    open('/procurement/p1', {
      ...load({ ...PURCHASE, orders: [ORDER] }),
      'DELETE /v1/procurement/receipts/r1': () => jsonResponse({ ...PURCHASE, orders: [empty] }),
    })
    fireEvent.click(
      await screen.findByRole('button', { name: 'Remove the delivery of 2026-01-15' }),
    )
    fireEvent.click(screen.getByRole('button', { name: 'Remove delivery' }))
    await waitFor(() => expect(screen.queryByTestId('receipt')).not.toBeInTheDocument())
  })
})
