import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../../api/session'
import OrderPage from '../../pages/OrderPage'
import OrdersPage from '../../pages/OrdersPage'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import type { OrderSummary, PlacedOrder, SalesOrder } from './types'

afterEach(() => vi.unstubAllGlobals())

const ME = { userId: 'u1', email: 'o@a.test', role: 'owner', workspaceId: 'w1', csrfToken: 'c' }

const SUMMARY: OrderSummary = {
  salesOrderId: 's1',
  buyerId: 'b1',
  buyerName: 'Zenith',
  reference: 'Z-1',
  orderedOn: '2026-01-05',
  dueOn: '2026-01-20',
  assignee: null,
  itemCount: 2,
  itemsDispatched: 1,
  deliveredOn: null,
  state: 'attention',
  reasons: [
    { kind: 'dispatch-overdue', subject: null, days: 1, quantity: null },
    { kind: 'material-short', subject: 'ROD', days: null, quantity: '10' },
  ],
  unknowns: ['assignee'],
}

const SUPPLY: PlacedOrder = {
  orderId: 'po1',
  purchaseId: 'p1',
  vendorName: 'Alpha',
  reference: 'PO-1',
  orderedOn: '2026-01-06',
  status: 'waiting',
  timing: 'overdue',
  expectedOn: '2026-01-16',
  completedOn: null,
  daysLate: 5,
}

const ORDER: SalesOrder = {
  ...SUMMARY,
  today: '2026-01-21',
  fileName: 'order.csv',
  lines: [
    {
      item: 'GEAR-1',
      description: 'Gear 40T',
      unit: 'nos',
      ordered: '40',
      dispatched: '42',
      delivered: '0',
      outstanding: '-2',
      fileRow: 2,
      source: 'GEAR-1,Gear 40T,nos,40',
    },
    {
      item: 'GEAR-2',
      description: null,
      unit: null,
      ordered: '10',
      dispatched: '0',
      delivered: '0',
      outstanding: '10',
      fileRow: 3,
      source: 'GEAR-2,,,10',
    },
  ],
  milestones: [
    { kind: 'material-ready', dueOn: '2026-01-10', doneOn: '2026-01-11' },
    { kind: 'production-done', dueOn: '2026-01-15', doneOn: null },
    { kind: 'inspection-done', dueOn: null, doneOn: null },
  ],
  dispatches: [
    {
      dispatchId: 'd1',
      dispatchedOn: '2026-01-18',
      reference: 'DC-1',
      deliveredOn: null,
      proofReference: null,
      lines: [{ item: 'GEAR-1', quantity: '42' }],
    },
  ],
  materials: {
    asOf: '2026-01-12',
    settledOn: null,
    fileName: 'stock.csv',
    items: [
      {
        item: 'ROD',
        description: null,
        unit: 'kg',
        needed: '100',
        available: '40',
        counted: '90',
        shared: false,
        arrived: '0',
        coming: '50',
        short: '10',
        status: 'short',
        fileRow: 2,
      },
    ],
  },
  supplies: [SUPPLY],
  cases: [{ caseId: 'c1', caseNumber: 'DF-1', invoiceNumber: 'INV-9', state: 'sent' }],
  allowedActions: ['assign-others'],
  unknowns: ['assignee', 'supply-date', 'shared-stock'],
}

type Handlers = Parameters<typeof mockApi>[0]

function open(path: string, handlers: Handlers) {
  const api = mockApi({ 'GET /v1/me': () => jsonResponse(ME), ...handlers })
  render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <Routes>
          <Route path="/orders" element={<OrdersPage />} />
          <Route path="/orders/:salesOrderId" element={<OrderPage />} />
        </Routes>
      </SessionProvider>
    </MemoryRouter>,
  )
  return api
}

const openOrder = (handlers: Handlers = {}, order: SalesOrder = ORDER) =>
  open('/orders/s1', {
    'GET /v1/orders/s1': () => jsonResponse(order),
    'GET /v1/procurement/orders': () =>
      jsonResponse({ items: [SUPPLY, { ...SUPPLY, orderId: 'po2', reference: 'PO-2' }] }),
    ...handlers,
  })

const type = (testId: string, value: string) =>
  fireEvent.change(screen.getByTestId(testId), { target: { value } })
const bodyOf = (calls: { method: string; init: RequestInit }[], method: string) =>
  JSON.parse(String(calls.find((c) => c.method === method)?.init.body))

describe('orders page', () => {
  it('says why each order needs attention and who has it', async () => {
    const done: OrderSummary = {
      ...SUMMARY,
      salesOrderId: 's2',
      reference: 'Z-2',
      state: 'delivered',
      reasons: [],
      deliveredOn: '2026-01-09',
      assignee: { userId: 'u2', email: 'asha@a.test' },
    }
    const unknown: OrderSummary = { ...SUMMARY, salesOrderId: 's3', state: 'unknown', dueOn: null, reasons: [] } // prettier-ignore
    open('/orders', {
      'GET /v1/orders': () =>
        jsonResponse({ today: '2026-01-21', items: [SUMMARY, unknown, done] }),
    })
    const [first, second, third] = await screen.findAllByTestId('order-row')
    expect(first).toHaveTextContent('Needs attention')
    expect(first).toHaveTextContent('Not fully dispatched, 1 day past the promised date')
    expect(first).toHaveTextContent('and 1 more')
    expect(first).toHaveTextContent('Nobody yet')
    expect(first).toHaveTextContent('1 of 2')
    expect(second).toHaveTextContent('No promised date')
    expect(third).toHaveTextContent('Completed on 2026-01-09')
    expect(third).toHaveTextContent('asha@a.test')
  })

  it('adds an order and opens it, keeping what was typed after a refusal', async () => {
    let refuse = true
    openOrders({
      'POST /v1/orders': () => {
        if (!refuse) return jsonResponse(ORDER, 201)
        refuse = false
        return errorResponse(422, 'validation_failed', 'Row 3: the quantity must be plain digits.')
      },
    })
    fireEvent.click(screen.getByTestId('sales-order-add'))
    await screen.findByTestId('sales-order-form')
    type('sales-order-buyer', 'b1')
    type('sales-order-reference', 'Z-1')
    fireEvent.submit(screen.getByTestId('sales-order-form'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('Row 3')
    expect(screen.getByTestId('sales-order-reference')).toHaveValue('Z-1')
    fireEvent.submit(screen.getByTestId('sales-order-form'))
    expect(await screen.findByRole('heading', { name: 'Order Z-1' })).toBeInTheDocument()
  })

  it('points to where buyers are added when there are none', async () => {
    openOrders({ 'GET /v1/buyers': () => jsonResponse({ items: [] }) })
    fireEvent.click(screen.getByTestId('sales-order-add'))
    expect(await screen.findByTestId('order-no-buyers')).toBeInTheDocument()
  })
})

const openOrders = (handlers: Handlers) =>
  open('/orders', {
    'GET /v1/orders': () => jsonResponse({ today: '2026-01-21', items: [] }),
    'GET /v1/buyers': () => jsonResponse({ items: [{ buyerId: 'b1', name: 'Zenith' }] }),
    'GET /v1/orders/s1': () => jsonResponse(ORDER),
    'GET /v1/procurement/orders': () => jsonResponse({ items: [] }),
    ...handlers,
  })

describe('order page', () => {
  it('shows every reason, what is unknown and the figures behind them', async () => {
    openOrder()
    const reasons = within(await screen.findByTestId('order-reasons')).getAllByRole('listitem')
    expect(reasons.map((r) => r.textContent)).toEqual([
      'Not fully dispatched, 1 day past the promised date',
      'ROD is short by 10',
    ])
    expect(screen.getByText(/counted after stock and linked supplier orders/)).toBeInTheDocument()
    const [undated, stock] = screen.getAllByTestId('order-unknown')
    expect(undated).toHaveTextContent('no expected date')
    expect(stock).toHaveTextContent('both may be counting the same stock')
    expect(screen.getByTestId('order-assignee')).toHaveTextContent('Nobody yet')
    expect(screen.getByRole('link', { name: 'INV-9' })).toHaveAttribute('href', '/cases/c1')
    const [extra, waiting] = screen.getAllByTestId('order-line')
    expect(extra).toHaveTextContent('0 (2 extra sent)')
    expect(extra).toHaveAttribute('title', 'order.csv, row 2: GEAR-1,Gear 40T,nos,40')
    expect(waiting).toHaveTextContent('10')
    expect(screen.getByTestId('material-row')).toHaveTextContent('Short')
    expect(screen.getByTestId('supply-row')).toHaveTextContent('Overdue by 5 days')
    expect(screen.getByTestId('step-production-done')).toHaveTextContent('planned for 2026-01-15')
    expect(screen.getByTestId('dispatch-row')).toHaveTextContent('Delivery not recorded')
  })

  it('takes the order, and lets the owner name someone else', async () => {
    const mine = { ...ORDER, assignee: { userId: 'u1', email: 'o@a.test' }, unknowns: [] }
    const { calls } = openOrder({
      'PUT /v1/orders/s1/assignee': () => jsonResponse(mine),
      'GET /v1/users': () =>
        jsonResponse({ users: [{ userId: 'u2', email: 'asha@a.test' }], invites: [] }),
    })
    fireEvent.click(await screen.findByRole('button', { name: 'Take it' }))
    await waitFor(() => expect(screen.getByTestId('order-assignee')).toHaveTextContent('o@a.test'))
    expect(bodyOf(calls, 'PUT')).toEqual({ userId: 'u1' })
    expect(screen.queryByRole('button', { name: 'Take it' })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Choose someone' }))
    await screen.findByRole('option', { name: 'asha@a.test' })
    type('order-assignee-choice', 'u2')
    await waitFor(() => expect(calls.filter((c) => c.method === 'PUT')).toHaveLength(2))
  })

  it('offers naming others only when the backend allows it', async () => {
    openOrder({}, { ...ORDER, allowedActions: [] })
    expect(await screen.findByRole('button', { name: 'Take it' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Choose someone' })).not.toBeInTheDocument()
  })

  it('sends the dates as they stand after an edit', async () => {
    const { calls } = openOrder({ 'PUT /v1/orders/s1/plan': () => jsonResponse(ORDER) })
    fireEvent.click(await screen.findByTestId('plan-edit'))
    type('plan-due', '')
    type('plan-production-done-done', '2026-01-19')
    fireEvent.click(screen.getByTestId('plan-save'))
    await screen.findByTestId('plan-edit')
    expect(bodyOf(calls, 'PUT')).toEqual({
      dueOn: null,
      milestones: [
        ORDER.milestones[0],
        { kind: 'production-done', dueOn: '2026-01-15', doneOn: '2026-01-19' },
        ORDER.milestones[2],
      ],
    })
  })

  it('records a dispatch with only the quantities typed', async () => {
    const { calls } = openOrder({ 'POST /v1/orders/s1/dispatches': () => jsonResponse(ORDER, 201) })
    fireEvent.click(await screen.findByTestId('dispatch-add'))
    expect(screen.getByTestId('dispatch-quantity-GEAR-2')).toHaveValue('')
    type('dispatch-date', '2026-01-21')
    expect(screen.getByTestId('dispatch-save')).toBeDisabled()
    type('dispatch-quantity-GEAR-2', '10')
    fireEvent.click(screen.getByTestId('dispatch-save'))
    await waitFor(() => expect(screen.queryByTestId('dispatch-form')).not.toBeInTheDocument())
    expect(bodyOf(calls, 'POST')).toEqual({
      dispatchedOn: '2026-01-21',
      reference: null,
      lines: [{ item: 'GEAR-2', quantity: '10' }],
    })
  })

  it('records and takes back a delivery, and removes a dispatch after asking', async () => {
    const delivered: SalesOrder = {
      ...ORDER,
      dispatches: [{ ...ORDER.dispatches[0], deliveredOn: '2026-01-19', proofReference: 'POD-1' }],
    }
    const { calls } = openOrder({
      'PUT /v1/orders/s1/dispatches/d1/delivery': ({ init }) =>
        jsonResponse(JSON.parse(String(init.body)).deliveredOn ? delivered : ORDER),
      'DELETE /v1/orders/s1/dispatches/d1': () => jsonResponse({ ...ORDER, dispatches: [] }),
    })
    fireEvent.click(await screen.findByRole('button', { name: 'Record delivery' }))
    type('delivery-date', '2026-01-19')
    type('delivery-proof', 'POD-1')
    fireEvent.click(screen.getByTestId('delivery-save'))
    expect(await screen.findByText('Delivered 2026-01-19, proof POD-1')).toBeInTheDocument()
    expect(bodyOf(calls, 'PUT')).toEqual({ deliveredOn: '2026-01-19', reference: 'POD-1' })
    fireEvent.click(screen.getByRole('button', { name: 'Undo delivery' }))
    expect(await screen.findByText('Delivery not recorded')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Remove the dispatch/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Remove dispatch' }))
    expect(await screen.findByText('Nothing dispatched yet.')).toBeInTheDocument()
  })

  it('links and unlinks supplier orders without losing the others', async () => {
    const { calls } = openOrder({ 'PUT /v1/orders/s1/supplies': () => jsonResponse(ORDER) })
    await screen.findByTestId('supply-choice')
    fireEvent.click(screen.getByTestId('tab-suppliers'))
    expect(screen.queryByRole('option', { name: 'PO-1, Alpha' })).not.toBeInTheDocument()
    type('supply-choice', 'po2')
    await waitFor(() => expect(bodyOf(calls, 'PUT')).toEqual({ orderIds: ['po1', 'po2'] }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Unlink PO-1' })).toBeEnabled())
    fireEvent.click(screen.getByRole('button', { name: 'Unlink PO-1' }))
    await waitFor(() => expect(calls.filter((c) => c.method === 'PUT')).toHaveLength(2))
    expect(JSON.parse(String(calls.at(-1)?.init.body))).toEqual({ orderIds: [] })
  })

  it('imports a material list and goes back to the list once the order is removed', async () => {
    openOrder(
      {
        'POST /v1/orders/s1/materials': () =>
          jsonResponse(
            { ...ORDER, materials: { ...ORDER.materials, settledOn: '2026-01-14' } },
            201,
          ),
        'DELETE /v1/orders/s1': () => new Response(null, { status: 204 }),
        'GET /v1/orders': () => jsonResponse({ today: '2026-01-21', items: [] }),
      },
      { ...ORDER, materials: null },
    )
    fireEvent.click(await screen.findByTestId('materials-add'))
    fireEvent.submit(screen.getByTestId('materials-form'))
    expect(await screen.findByTestId('material-row')).toBeInTheDocument()
    expect(screen.getByTestId('materials-settled')).toHaveTextContent('ready or used on 2026-01-14')
    fireEvent.click(screen.getByTestId('order-remove'))
    const dialog = await screen.findByRole('dialog')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Remove order' }))
    expect(await screen.findByTestId('orders-empty')).toBeInTheDocument()
  })

  it('shows a failed load with a way to try again', async () => {
    openOrder({ 'GET /v1/orders/s1': () => errorResponse(404, 'not_found', 'Not found') })
    expect(await screen.findByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })
})
