import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { ZohoInvoices } from '../features/cases/ZohoInvoices'
import { ZohoOrders } from '../features/orders/ZohoOrders'
import { ZohoStock } from '../features/signals/ZohoStock'
import { errorResponse, jsonResponse, mockApi } from '../test/mockApi'
import type { Call } from '../test/mockApi'
import { ConnectedImport } from './ConnectedImport'
import { ZohoCompanies } from './ZohoCompanies'

vi.mock('../api/session', () => ({ useSession: () => ({ sessionKey: 0 }) }))
afterEach(() => vi.unstubAllGlobals())
const sentBody = (call: Call | undefined) => JSON.parse(call!.init.body as string) as unknown
const post = (calls: Call[], path: string) =>
  calls.find((c) => c.method === 'POST' && c.path === path)

it('offers an import only where the account is connected', async () => {
  const { fn } = mockApi({ 'GET /v1/connections': () => errorResponse(500, 'server_error', 'no') })
  const { unmount } = render(
    <ConnectedImport kind="zoho" title="Import" testId="go">
      {() => <p>Inside</p>}
    </ConnectedImport>,
  )
  await waitFor(() => expect(fn).toHaveBeenCalled())
  expect(screen.queryByTestId('go')).not.toBeInTheDocument()
  unmount()

  mockApi({
    'GET /v1/connections': () => jsonResponse({ connections: [{ kind: 'zoho' }], available: [] }),
  })
  render(
    <ConnectedImport kind="zoho" title="Import" testId="go">
      {(close) => <button onClick={close}>Done</button>}
    </ConnectedImport>,
  )
  fireEvent.click(await screen.findByTestId('go'))
  fireEvent.click(await screen.findByText('Done'))
  await waitFor(() => expect(screen.queryByText('Done')).not.toBeInTheDocument())
})

it('shows the items of the chosen orders before one is added', async () => {
  const draft = {
    party: 'Kaveri',
    buyerId: 'b1',
    reference: 'PO-1',
    orderedOn: '2026-12-01',
    dueOn: null,
    lines: [{ item: 'ROD', unit: 'kg', quantity: '4' }],
    alreadyAdded: false,
    problem: null,
  }
  const { calls } = mockApi({
    'GET /v1/buyers': () => jsonResponse({ items: [{ buyerId: 'b1', name: 'Kaveri' }] }),
    'GET /v1/connections/zoho/orders': () =>
      jsonResponse({
        orders: [
          {
            orderId: '1',
            party: 'Kaveri',
            reference: 'PO-1',
            orderedOn: '2026-12-01',
            status: 'open',
          },
          { orderId: '2', party: 'Globex', reference: 'G-1', orderedOn: null, status: 'open' },
        ],
        more: true,
      }),
    'POST /v1/connections/zoho/orders/drafts': () =>
      jsonResponse({ fileName: 'Zoho Books', orders: [draft] }),
    'POST /v1/orders': () => jsonResponse({}, 201),
  })
  const onAdded = vi.fn()
  render(<ZohoOrders onAdded={onAdded} onClose={() => undefined} />)
  fireEvent.change(await screen.findByTestId('zoho-order-search'), { target: { value: 'kav' } })
  expect(screen.getAllByTestId('zoho-order-item')).toHaveLength(1)
  expect(screen.getByText(/Only the newest ones/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByTestId('zoho-order-add'))
  expect(await screen.findByText(/ROD: 4 kg/)).toBeInTheDocument()
  expect(post(calls, '/v1/orders')).toBeUndefined()
  fireEvent.click(screen.getByTestId('tally-add'))
  await waitFor(() => expect(onAdded).toHaveBeenCalled())
  expect(sentBody(post(calls, '/v1/connections/zoho/orders/drafts'))).toEqual({ orderIds: ['1'] })
  fireEvent.click(screen.getByRole('button', { name: 'Back to the list' }))
  expect(await screen.findByTestId('zoho-order-search')).toBeInTheDocument()
})

it('adds chosen companies and says which were here', async () => {
  const path = '/v1/connections/zoho/companies/customer'
  const { calls } = mockApi({
    [`GET ${path}`]: () =>
      jsonResponse({
        companies: [
          { contactId: '1', name: 'Kaveri', email: 'a@k.test', alreadyAdded: false },
          { contactId: '2', name: 'Old', email: null, alreadyAdded: true },
        ],
        more: false,
      }),
    [`POST ${path}`]: () => jsonResponse({ added: 1, skipped: ['Old'] }, 201),
  })
  const onAdded = vi.fn()
  render(<ZohoCompanies kind="customer" one="buyer" onAdded={onAdded} />)
  const [first, second] = await screen.findAllByRole('checkbox')
  expect(second).toBeDisabled()
  fireEvent.click(first)
  fireEvent.click(screen.getByRole('button', { name: 'Add 1 buyer' }))
  expect(await screen.findByText(/1 buyer added\. Here already: Old\./)).toBeInTheDocument()
  expect(sentBody(post(calls, path))).toEqual({ contactIds: ['1'] })
  expect(onAdded).toHaveBeenCalledOnce()
})

it('takes the stock over and says what was left out', async () => {
  mockApi({
    'POST /v1/connections/zoho/stock': () => jsonResponse({ items: 2, leftOut: 1 }, 201),
    'GET /v1/signals': () => jsonResponse({ stock: null }),
  })
  const onChanged = vi.fn()
  render(<ZohoStock onChanged={onChanged} />)
  fireEvent.click(screen.getByTestId('zoho-stock-add'))
  expect(await screen.findByTestId('zoho-stock-done')).toHaveTextContent(
    '2 items counted. 1 item left out',
  )
  expect(onChanged).toHaveBeenCalledWith({ stock: null })
})

it('makes a case from one invoice', async () => {
  const invoice = {
    invoiceId: '801',
    invoiceNumber: 'INV-9',
    party: 'Kaveri',
    buyerId: null,
    poReference: '',
    date: '2026-12-02',
    total: '1020700.50',
    currency: 'INR',
    alreadyAdded: false,
  }
  const { calls } = mockApi({
    'GET /v1/connections/zoho/invoices': () =>
      jsonResponse({
        invoices: [
          invoice,
          { ...invoice, invoiceId: '7', invoiceNumber: 'INV-7', alreadyAdded: true },
        ],
        more: true,
      }),
    'POST /v1/connections/zoho/invoices/801/case': () => jsonResponse({ caseId: 'c9' }, 201),
  })
  render(
    <MemoryRouter>
      <Routes>
        <Route
          path="/"
          element={<ZohoInvoices buyers={[{ buyerId: 'b1', name: 'Kaveri Pumps' }]} />}
        />
        <Route path="/cases/c9" element={<p>The case</p>} />
      </Routes>
    </MemoryRouter>,
  )
  expect(await screen.findByText(/In a case already/)).toBeInTheDocument()
  expect(screen.getByText(/INR 10,20,700\.50$/)).toBeInTheDocument()
  fireEvent.click(screen.getByTestId('zoho-invoice-open'))
  expect(screen.getByTestId('zoho-invoice-submit')).toBeDisabled()
  fireEvent.change(screen.getByTestId('zoho-invoice-buyer'), { target: { value: 'b1' } })
  fireEvent.change(screen.getByTestId('zoho-invoice-po'), { target: { value: 'PO-77' } })
  fireEvent.click(screen.getByTestId('zoho-invoice-submit'))
  expect(await screen.findByText('The case')).toBeInTheDocument()
  expect(sentBody(post(calls, '/v1/connections/zoho/invoices/801/case'))).toEqual({
    buyerId: 'b1',
    poReference: 'PO-77',
  })
})
