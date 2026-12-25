import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../../api/session'
import StockPage from '../../pages/StockPage'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import type { Signals } from './types'

afterEach(() => vi.unstubAllGlobals())

const ME = { userId: 'u1', email: 'o@a.test', role: 'owner', workspaceId: 'w1', csrfToken: 'c' }
const EARLY = { salesOrderId: 's1', reference: 'Z-1', buyerName: 'Zenith', dueOn: '2026-02-01' }
const LATE = { salesOrderId: 's2', reference: 'Z-2', buyerName: 'Orbit', dueOn: null }

const EMPTY: Signals = {
  today: '2026-01-21',
  stock: null,
  work: null,
  materials: [],
  centres: [],
  unknowns: { noMaterialList: [], noWork: [], unmatchedWork: [] },
}

const FULL: Signals = {
  ...EMPTY,
  stock: { asOf: '2026-01-20', ageDays: 1, fileName: 'stock.csv', rowCount: 2 },
  work: { asOf: '2026-01-21', ageDays: 0, fileName: 'work.csv', rowCount: 3 },
  materials: [
    {
      item: 'ROD',
      description: 'Bright bar',
      unit: 'kg',
      counted: '120',
      setAside: '20',
      needed: '180',
      inHand: '100',
      coming: '30',
      short: '50',
      shared: false,
      orders: [
        { ...EARLY, needed: '110', coming: '10', short: '0', status: 'coming' },
        { ...LATE, needed: '70', coming: '20', short: '50', status: 'short' },
      ],
      notLinked: [{ purchaseId: 'p1', reference: 'PO-9', vendorName: 'Alpha', quantity: '40' }],
    },
    {
      item: 'BOLT',
      description: null,
      unit: null,
      counted: null,
      setAside: null,
      needed: '5',
      inHand: '5',
      coming: '0',
      short: '0',
      shared: true,
      orders: [{ ...EARLY, needed: '5', coming: '0', short: '0', status: 'ready' }],
      notLinked: [],
    },
  ],
  centres: [
    {
      name: 'CNC',
      hoursPerDay: '10',
      daysPerWeek: 6,
      undatedHours: '7',
      orders: [{ ...EARLY, hours: '16', promisedHours: '46', availableHours: '40', short: '6' }],
    },
    {
      name: 'Paint',
      hoursPerDay: null,
      daysPerWeek: null,
      undatedHours: '0',
      orders: [{ ...EARLY, hours: '2', promisedHours: '2', availableHours: null, short: null }],
    },
  ],
  unknowns: {
    noMaterialList: [LATE],
    noWork: [],
    unmatchedWork: [
      { fileRow: 4, order: 'X-9', buyer: null, centre: 'CNC', hours: '3', problem: 'no-order' },
      {
        fileRow: 5,
        order: 'Z-1',
        buyer: 'Z',
        centre: 'CNC',
        hours: '1',
        problem: 'several-orders',
      },
    ],
  },
}

function open(signals: Signals, handlers: Parameters<typeof mockApi>[0] = {}) {
  const api = mockApi({
    'GET /v1/me': () => jsonResponse(ME),
    'GET /v1/signals': () => jsonResponse(signals),
    ...handlers,
  })
  render(
    <MemoryRouter>
      <SessionProvider>
        <StockPage />
      </SessionProvider>
    </MemoryRouter>,
  )
  return api
}

describe('stock and capacity page', () => {
  it('names each order that is short, and what is counted or not', async () => {
    open(FULL)
    const [rod, bolt] = await screen.findAllByTestId('needed-item')
    expect(rod).toHaveTextContent('120 counted, 20 set aside')
    expect(rod).toHaveTextContent('Z-1, Zenith, promised 2026-02-01: waiting for 10 kg')
    expect(rod).toHaveTextContent('Z-2, Orbit, no promised date: short 50 kg')
    expect(rod).toHaveTextContent('PO-9 from Alpha still owes 40 kg and is not linked')
    expect(within(rod).getByRole('link', { name: 'Z-2' })).toHaveAttribute('href', '/orders/s2')
    expect(bolt).toHaveTextContent('not in the stock count')
    expect(bolt).toHaveTextContent('may be the same stock')
    expect(screen.getByTestId('stock-source')).toHaveTextContent('2026-01-20 (yesterday)')
  })

  it('compares hours only where somebody said how much the centre works', async () => {
    open(FULL)
    const [cnc, paint] = await screen.findAllByTestId('work-centre')
    expect(cnc).toHaveTextContent('Works 10 hours a day, Monday to Saturday')
    expect(within(cnc).getByTestId('status-chip-danger')).toHaveTextContent('6')
    expect(cnc).toHaveTextContent('7 more hours are for orders without a promised date')
    expect(paint).toHaveTextContent('Nobody has said how many hours it works')
    expect(within(paint).getAllByText('Not known')).toHaveLength(2)
  })

  it('lists what was not checked', async () => {
    open(FULL)
    const unknowns = await screen.findByTestId('signals-unknowns')
    expect(unknowns).toHaveTextContent('Orders without a material listZ-2, Orbit')
    expect(unknowns).toHaveTextContent('Row 4: X-9, 3 hours at CNC. No order has this number.')
    expect(unknowns).toHaveTextContent('Row 5: Z-1 (Z), 1 hour at CNC. More than one buyer')
  })

  it('imports a stock count and shows the new page, keeping the form after a refusal', async () => {
    let refuse = true
    const api = open(EMPTY, {
      'POST /v1/signals/stock': () => {
        if (!refuse) return jsonResponse(FULL, 201)
        refuse = false
        return errorResponse(422, 'validation_failed', 'Row 2: the quantity must be plain digits.')
      },
    })
    expect(await screen.findByTestId('signals-no-materials')).toBeInTheDocument()
    fireEvent.click(screen.getByTestId('stock-add'))
    fireEvent.change(screen.getByTestId('stock-date'), { target: { value: '2026-01-20' } })
    fireEvent.submit(screen.getByTestId('stock-form'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('Row 2')
    fireEvent.submit(screen.getByTestId('stock-form'))
    expect(await screen.findAllByTestId('needed-item')).toHaveLength(2)
    const sent = api.calls.filter((c) => c.method === 'POST')[1].init.body as FormData
    expect(sent.get('asOf')).toBe('2026-01-20')
  })

  it('saves the hours of a centre, and takes them back when left empty', async () => {
    const api = open(FULL, { 'PUT /v1/signals/hours': () => jsonResponse(EMPTY) })
    const [cnc] = await screen.findAllByTestId('work-centre')
    fireEvent.click(within(cnc).getByTestId('hours-edit'))
    fireEvent.change(screen.getByTestId('hours-per-day'), { target: { value: ' ' } })
    fireEvent.change(screen.getByTestId('hours-days'), { target: { value: '7' } })
    fireEvent.click(screen.getByTestId('hours-save'))
    expect(await screen.findByTestId('signals-no-work')).toBeInTheDocument()
    const put = api.calls.find((c) => c.method === 'PUT')
    expect(JSON.parse(String(put?.init.body))).toEqual({
      centre: 'CNC',
      hoursPerDay: null,
      daysPerWeek: 7,
    })
  })
})
