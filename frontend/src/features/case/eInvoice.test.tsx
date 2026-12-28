import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { BUYER_GST, SELLER_GST } from '../../test/gstNumbers'
import { jsonResponse, mockApi } from '../../test/mockApi'
import { EInvoice } from './EInvoice'

vi.mock('../../api/session', () => ({ useSession: () => ({ sessionKey: 0 }) }))
afterEach(() => vi.unstubAllGlobals())
const PATH = '/v1/documents/d1/e-invoice'
const code = {
  signature: 'valid',
  irn: 'abc',
  kind: 'invoice',
  sellerGstNumber: SELLER_GST,
  lineCount: 2,
}
const check = (
  key: string,
  onCode: string | null,
  inCase: string | null,
  same: boolean | null,
) => ({
  key,
  onCode,
  inCase,
  same,
})

it('sets the code beside the case and offers the GST number the buyer lacks', async () => {
  let known: string | null = null
  const { calls } = mockApi({
    [`GET ${PATH}`]: () =>
      jsonResponse({
        code,
        checks: [
          check('invoice-number', 'INV-9', 'INV-9', true),
          check('invoice-total', '100.00', '90.00', false),
          check('buyer-gst-number', BUYER_GST, known, known ? true : null),
        ],
      }),
    'PUT /v1/gst-numbers/buyer/b1': () => {
      known = BUYER_GST
      return jsonResponse({ gst: null })
    },
  })
  render(<EInvoice documentId="d1" buyerId="b1" />)
  expect(calls).toHaveLength(0)
  fireEvent.click(screen.getByTestId('einvoice-open'))
  expect(await screen.findByTestId('einvoice-signature')).toHaveTextContent('government signed')
  expect(screen.getByTestId('einvoice-invoice-number')).toHaveTextContent('Same')
  expect(screen.getByTestId('einvoice-invoice-total')).toHaveTextContent('Different')
  fireEvent.click(screen.getByRole('button', { name: /Save this GST number/ }))
  await waitFor(() =>
    expect(screen.getByTestId('einvoice-buyer-gst-number')).toHaveTextContent('Same'),
  )
  expect(screen.queryByRole('button', { name: /Save this GST/ })).not.toBeInTheDocument()
})

it.each([
  ['broken', 'not genuine'],
  ['unknown-key', 'cannot say'],
])('never offers what an unproven code says (%s)', async (signature, words) => {
  mockApi({
    [`GET ${PATH}`]: () =>
      jsonResponse({
        code: { ...code, signature },
        checks: [check('buyer-gst-number', BUYER_GST, null, null)],
      }),
  })
  render(<EInvoice documentId="d1" buyerId="b1" />)
  fireEvent.click(screen.getByTestId('einvoice-open'))
  expect(await screen.findByTestId('einvoice-signature')).toHaveTextContent(words)
  expect(screen.queryByRole('button', { name: /Save this GST/ })).not.toBeInTheDocument()
})

it('says when the PDF has no such code', async () => {
  mockApi({ [`GET ${PATH}`]: () => jsonResponse({ code: null, checks: [] }) })
  render(<EInvoice documentId="d1" buyerId="b1" />)
  fireEvent.click(screen.getByTestId('einvoice-open'))
  expect(await screen.findByTestId('no-einvoice')).toBeInTheDocument()
})
