import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../../api/session'
import OverviewPage from '../../pages/OverviewPage'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import type { Customer, Inbox, Month, Patterns, Trends } from './types'
import { repeatText } from './words'

afterEach(() => vi.unstubAllGlobals())

const ME = { userId: 'u1', email: 'o@a.test', role: 'owner', workspaceId: 'w1', csrfToken: 'c' }
const NO_INBOX: Inbox = {
  today: '2026-03-01',
  orders: [],
  cases: [],
  receipts: [],
  purchases: [],
  records: [],
}
const NOTHING: Patterns = {
  today: '2026-03-01',
  period: { name: 'all', first: null, last: null },
  undated: 0,
  minHistory: 5,
  cash: {
    invoiced: '0.00',
    received: '0.00',
    adjusted: '0.00',
    outstanding: '0.00',
    overpaid: '0.00',
    outstandingByAge: {},
    unagedOutstanding: '0.00',
    counts: {},
  },
  customers: [],
  prices: [],
  margins: { orders: [], leftOut: [] },
  repeats: [],
}
const MONTH: Month = {
  month: '2026-02',
  invoiced: '0.00',
  invoices: 0,
  received: '0.00',
  supplierDue: 0,
  supplierLate: 0,
  dispatchDue: 0,
  dispatchLate: 0,
}
const NO_MONTHS: Trends = { today: '2026-03-01', undatedInvoices: 0, months: [MONTH] }
const ZENITH: Customer = {
  buyerId: 'b1',
  name: 'Zenith',
  invoiced: '700.00',
  invoicedShare: '70',
  outstanding: '300.00',
  outstandingShare: '75',
  unknownTotals: 1,
  paidCount: 4,
  typicalDaysToPay: null,
  checked: 3,
  withExceptions: 2,
  invoices: [
    {
      caseId: 'k1',
      caseNumber: 'C-0001',
      invoiceNumber: 'INV-1',
      total: '700.00',
      outstanding: '300.00',
      daysToPay: 12,
      exceptions: 1,
    },
    {
      caseId: 'k2',
      caseNumber: 'C-0002',
      invoiceNumber: null,
      total: null,
      outstanding: null,
      daysToPay: null,
      exceptions: 0,
    },
  ],
}

function open(
  inbox: Inbox | Response = NO_INBOX,
  patterns: Patterns = NOTHING,
  trends: Trends = NO_MONTHS,
) {
  const api = mockApi({
    'GET /v1/me': () => jsonResponse(ME),
    'GET /v1/insights/inbox': () => (inbox instanceof Response ? inbox : jsonResponse(inbox)),
    'GET /v1/insights/patterns': () => jsonResponse(patterns),
    'GET /v1/insights/trends': () => jsonResponse(trends),
    'GET /v1/ask/examples': () => jsonResponse({ examples: [] }),
  })
  render(
    <MemoryRouter>
      <SessionProvider>
        <OverviewPage />
      </SessionProvider>
    </MemoryRouter>,
  )
  return api
}

describe('overview page', () => {
  it('says what is missing when nothing is recorded yet', async () => {
    open()
    expect(await screen.findByTestId('inbox-clear')).toBeVisible()
    for (const [part, id] of [
      ['customers', 'customers-none'],
      ['months', 'months-none'],
      ['costs', 'prices-none'],
      ['costs', 'margins-none'],
      ['repeats', 'repeats-none'],
    ]) {
      fireEvent.click(screen.getByTestId(`tab-${part}`))
      expect(await screen.findByTestId(id)).toBeVisible()
    }
  })

  it('keeps the figures when the list of what waits cannot be read', async () => {
    open(errorResponse(500, 'internal', 'Something went wrong.'))
    expect(await screen.findByRole('button', { name: /retry/i })).toBeVisible()
    fireEvent.click(screen.getByTestId('tab-customers'))
    expect(await screen.findByTestId('customers-none')).toBeVisible()
  })

  it('names each waiting record with its reason and a link', async () => {
    const order = { salesOrderId: 's1', reference: 'SO-1', buyerName: 'Zenith', dueOn: null }
    open({
      ...NO_INBOX,
      orders: Array.from({ length: 6 }, (_, i) => ({
        ...order,
        salesOrderId: `s${i}`,
        reasons: [{ kind: 'dispatch-overdue' as const, subject: null, days: 1, quantity: null }],
      })),
      cases: [
        {
          caseId: 'k1',
          caseNumber: 'C-0001',
          buyerName: 'Zenith',
          invoiceNumber: null,
          issues: ['Quantity differs'],
          waiting: 'approval',
        },
      ],
      receipts: [{ statementId: 't1', fileName: 'bank.csv', count: 2, amount: '450.50' }],
      purchases: [
        { orderId: 'o1', purchaseId: 'p1', reference: 'PO-1', vendorName: 'Alpha', daysLate: 4 },
      ],
      records: [
        {
          requiredId: 'r1',
          name: 'Licence',
          vendorName: null,
          status: 'missing',
          on: null,
          days: null,
        },
      ],
    })
    const orders = await screen.findByRole('region', { name: 'Customer orders' })
    expect(within(orders).getAllByTestId('inbox-entry')).toHaveLength(5)
    expect(within(orders).getByRole('link', { name: 'All 6' })).toHaveAttribute('href', '/orders')
    const cases = screen.getByRole('region', { name: 'Invoice cases' })
    expect(cases).toHaveTextContent('A message waits for approval. Quantity differs')
    expect(screen.getByRole('link', { name: 'PO-1' })).toHaveAttribute('href', '/procurement/p1')
    expect(screen.getByText('Delivery is 4 days overdue')).toBeVisible()
    expect(screen.getByText('2 receipts without an invoice, 450.50 in all')).toBeVisible()
    expect(screen.getByText('No copy')).toBeVisible()
  })

  it('shows the invoices behind a customer and says when history is too short', async () => {
    open(NO_INBOX, { ...NOTHING, customers: [ZENITH] })
    const row = await screen.findByTestId('customer')
    expect(row).toHaveTextContent('700.0070% of all')
    expect(row).toHaveTextContent('1 case without a confirmed total')
    expect(row).toHaveTextContent('Too little history4 paid invoices')
    expect(row).toHaveTextContent('2 of 3 checked')
    expect(screen.queryByTestId('customer-invoice')).toBeNull()
    fireEvent.click(screen.getByTestId('tab-customers'))
    fireEvent.click(screen.getByRole('button', { name: 'Show invoices of Zenith' }))
    const [known, unknown] = screen.getAllByTestId('customer-invoice')
    expect(known).toHaveTextContent('paid after 12 days')
    expect(within(known).getByRole('link')).toHaveAttribute('href', '/cases/k1')
    expect(unknown).toHaveTextContent('not confirmednot known')
  })

  it('shows price moves, material against the invoice and why an order is left out', async () => {
    const last = {
      purchaseId: 'p2',
      reference: 'PO-2',
      vendorName: 'Beta',
      orderedOn: '2026-02-10',
      unitPrice: '66.00',
    }
    const move = {
      item: 'rod',
      unit: 'kg',
      changePercent: '10',
      extraCost: '300.00',
      quantity: '50',
      last,
      before: { ...last, purchaseId: 'p1', reference: 'PO-1', unitPrice: '60.00' },
    }
    const order = { salesOrderId: 's1', reference: 'SO-1', buyerName: 'Zenith' }
    open(NO_INBOX, {
      ...NOTHING,
      prices: [move, { ...move, item: 'bolt', changePercent: '-5', extraCost: '-20.00' }],
      margins: {
        orders: [
          {
            ...order,
            invoiced: '1500.00',
            material: '600.00',
            left: '900.00',
            materialShare: '40',
          },
        ],
        leftOut: [{ reason: 'no-price', orders: [{ ...order, salesOrderId: 's2' }] }],
      },
    })
    const [dearer, cheaper] = await screen.findAllByTestId('price-move')
    expect(dearer).toHaveTextContent('10% dearer')
    expect(dearer).toHaveTextContent('300.00 more')
    expect(cheaper).toHaveTextContent('5% cheaper')
    expect(cheaper).toHaveTextContent('20.00 less')
    expect(screen.getByTestId('order-margin')).toHaveTextContent('600.0040%1,500.00900.00')
    expect(screen.getByTestId('margin-left-out')).toHaveTextContent('no purchase-order price')
  })

  it('asks for the chosen period and says what it leaves out', async () => {
    const api = open(NO_INBOX, {
      ...NOTHING,
      period: { name: 'this-month', first: '2026-03-01', last: '2026-03-01' },
      undated: 2,
    })
    fireEvent.click(screen.getByTestId('tab-customers'))
    expect(await screen.findByText('No invoice is dated in this period.')).toBeVisible()
    const panel = screen.getByRole('tabpanel')
    fireEvent.change(within(panel).getByRole('combobox', { name: 'Period' }), {
      target: { value: 'last-3-months' },
    })
    expect(await within(panel).findByTestId('period-days')).toHaveTextContent(
      '1 March 2026 to 1 March 2026. 2 cases without a confirmed invoice date are not in it.',
    )
    expect(api.calls.some((c) => c.path.endsWith('patterns?period=last-3-months'))).toBe(true)
  })

  it('shows each month as bars and as figures', async () => {
    open(NO_INBOX, NOTHING, {
      ...NO_MONTHS,
      undatedInvoices: 1,
      months: [
        MONTH,
        {
          ...MONTH,
          month: '2026-03',
          invoiced: '120000.00',
          invoices: 2,
          received: '40000.00',
          supplierDue: 3,
          supplierLate: 1,
        },
      ],
    })
    fireEvent.click(screen.getByTestId('tab-months'))
    const chart = await screen.findByRole('list', { name: 'Invoiced and received by month' })
    expect(within(chart).getAllByRole('listitem')).toHaveLength(2)
    const [march, february] = screen.getAllByTestId('month')
    expect(march).toHaveTextContent('March 20261,20,000.002 invoices40,000.001 of 3 late')
    expect(february).toHaveTextContent('None due')
    expect(screen.getByText(/1 case without a confirmed total or date/)).toBeVisible()
  })

  it('lists repeats with the records they were counted from', async () => {
    const records = [{ type: 'purchase' as const, id: 'p1', label: 'PO-1' }]
    const late = {
      kind: 'supplier-late' as const,
      subject: 'delivery',
      who: 'Alpha',
      count: 2,
      outOf: 3,
      records,
    }
    open(NO_INBOX, { ...NOTHING, repeats: [late] })
    const row = await screen.findByTestId('repeat')
    expect(row).toHaveTextContent('Alpha delivered late: 2 of 3 orders due so far')
    fireEvent.click(screen.getByTestId('tab-repeats'))
    expect(within(row).getByRole('link')).toHaveAttribute('href', '/procurement/p1')
    expect(
      [
        { ...late, kind: 'exception' as const, subject: 'quantity-mismatch', who: 'Zenith' },
        { ...late, kind: 'missing-document' as const, subject: 'buyer-receipt' },
        { ...late, kind: 'step-late' as const, subject: 'inspection-done' },
        { ...late, kind: 'sent-late' as const },
      ].map(repeatText),
    ).toEqual([
      'Quantity does not agree: 2 of 3 checked invoices to Zenith',
      'Buyer’s goods receipt missing: 2 of 3 checked cases',
      'Inspection passed later than planned: 2 of 3 orders',
      'Dispatched after the promised date: 2 of 3 orders due so far',
    ])
  })
})
