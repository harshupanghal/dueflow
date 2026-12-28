import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { BUYER_GST } from '../test/gstNumbers'
import { errorResponse, jsonResponse, mockApi } from '../test/mockApi'
import { GstNumber } from './GstNumber'

afterEach(() => vi.unstubAllGlobals())
const PATH = '/v1/gst-numbers/buyer/b1'
const kept = { number: BUYER_GST, status: null, legalName: null, checkedAt: null }
const props = { kind: 'buyer' as const, companyId: 'b1', companyName: 'Kaveri' }

it('keeps what was typed after a refusal, then shows the number', async () => {
  const answers = [
    errorResponse(422, 'validation_failed', 'This is not a GST number.'),
    jsonResponse({ gst: kept }),
  ]
  const { calls } = mockApi({ [`PUT ${PATH}`]: () => answers.shift()! })
  render(<GstNumber {...props} gst={null} canCheck />)
  expect(screen.queryByRole('button', { name: /Check/ })).not.toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Add GST number of Kaveri' }))
  fireEvent.change(await screen.findByTestId('gst-input'), { target: { value: '27aapfu' } })
  fireEvent.click(screen.getByTestId('gst-save'))
  expect(await screen.findByText('This is not a GST number.')).toBeInTheDocument()
  expect(screen.getByTestId('gst-input')).toHaveValue('27aapfu')
  fireEvent.click(screen.getByTestId('gst-save'))
  expect(await screen.findByText(`GST number ${BUYER_GST}`)).toBeInTheDocument()
  expect(JSON.parse(calls[0].init.body as string)).toEqual({ gstNumber: '27aapfu' })
})

it('checks a number only where an account for that is connected', async () => {
  const gst = { ...kept, status: 'not-active', legalName: 'KAVERI LTD', checkedAt: '2026-12-28' }
  mockApi({ [`POST ${PATH}/check`]: () => jsonResponse({ gst }) })
  const { rerender } = render(<GstNumber {...props} gst={kept} canCheck={false} />)
  expect(screen.queryByRole('button', { name: /Check/ })).not.toBeInTheDocument()
  rerender(<GstNumber {...props} gst={kept} canCheck />)
  fireEvent.click(screen.getByRole('button', { name: 'Check GST number of Kaveri' }))
  await waitFor(() =>
    expect(screen.getByTestId('gst-number')).toHaveTextContent(/not active .* as KAVERI LTD/),
  )
})
