import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../../api/session'
import PurchasesPage from '../../pages/PurchasesPage'
import VendorPage from '../../pages/VendorPage'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import type { Vendor, VendorDetail } from './types'

afterEach(() => vi.unstubAllGlobals())

const ME = { userId: 'u1', email: 'o@a.test', role: 'owner', workspaceId: 'w1', csrfToken: 'c' }
const VENDOR: Vendor = {
  vendorId: 'v1',
  name: 'Alpha',
  gst: null,
  quotationCount: 2,
  orderCount: 3,
  deliveries: { 'on-time': 1, late: 2, overdue: 0, due: 0, 'no-date': 0 },
}
const DETAIL: VendorDetail = {
  ...VENDOR,
  orders: [
    {
      orderId: 'o1',
      purchaseId: 'p1',
      purchaseTitle: 'Steel for March',
      reference: 'PO-1',
      orderedOn: '2026-01-10',
      status: 'received',
      timing: 'late',
      expectedOn: '2026-01-17',
      completedOn: '2026-01-20',
      daysLate: 3,
      differences: 2,
    },
  ],
  items: [
    {
      item: 'MS-10',
      prices: [
        {
          quotationId: 'q2',
          purchaseId: 'p2',
          reference: 'Q-2',
          quotedOn: '2026-02-05',
          quantity: '100',
          unit: 'kg',
          unitPrice: '66.00',
          change: '6.00',
          changePercent: '10.0',
        },
        {
          quotationId: 'q1',
          purchaseId: 'p1',
          reference: 'Q-1',
          quotedOn: '2026-01-05',
          quantity: '250',
          unit: 'kg',
          unitPrice: '60.00',
          change: null,
          changePercent: null,
        },
      ],
    },
  ],
}

function open(path: string, handlers: Parameters<typeof mockApi>[0]) {
  mockApi({ 'GET /v1/me': () => jsonResponse(ME), ...handlers })
  render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <Routes>
          <Route path="/procurement" element={<PurchasesPage />} />
          <Route path="/procurement/vendors/:vendorId" element={<VendorPage />} />
        </Routes>
      </SessionProvider>
    </MemoryRouter>,
  )
}

describe('suppliers', () => {
  it('are listed with their orders counted by delivery outcome', async () => {
    open('/procurement', {
      'GET /v1/procurement/purchases': () => jsonResponse({ items: [] }),
      'GET /v1/procurement/vendors': () => jsonResponse({ items: [VENDOR] }),
    })
    fireEvent.click(await screen.findByTestId('tab-suppliers'))
    const cells = within(await screen.findByTestId('vendor-row')).getAllByRole('cell')
    expect(cells.map((c) => c.textContent)).toEqual(['Alpha', '2', '3', '1', '2', '0', '0', '0'])
    expect(screen.getByRole('link', { name: 'Alpha' })).toHaveAttribute(
      'href',
      '/procurement/vendors/v1',
    )
  })

  it('show each order and how each price moved', async () => {
    open('/procurement/vendors/v1', {
      'GET /v1/procurement/vendors/v1': () => jsonResponse(DETAIL),
    })
    const order = await screen.findByTestId('vendor-order')
    expect(order).toHaveTextContent('Delivered 3 days late')
    expect(within(order).getByRole('link')).toHaveAttribute('href', '/procurement/p1')
    const [newest, oldest] = screen.getAllByTestId('vendor-price')
    expect(newest).toHaveTextContent('100 kg66.00+6.00 (+10.0%)')
    expect(oldest).toHaveTextContent('250 kg60.00—')
  })

  it('still have a page when their quotations were removed', async () => {
    open('/procurement/vendors/v1', {
      'GET /v1/procurement/vendors/v1': () => jsonResponse({ ...DETAIL, orders: [], items: [] }),
    })
    expect(await screen.findByText(/No quotations from this supplier/)).toBeInTheDocument()
  })

  it('report a supplier that is not there', async () => {
    open('/procurement/vendors/v9', {
      'GET /v1/procurement/vendors/v9': () => errorResponse(404, 'not_found', 'no'),
    })
    expect(await screen.findByText(/We could not find that/)).toBeInTheDocument()
  })
})
