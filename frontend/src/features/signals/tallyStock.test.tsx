import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { jsonResponse, mockApi } from '../../test/mockApi'
import { TallyStock } from './TallyStock'

vi.mock('../../api/session', () => ({ useSession: () => ({ sessionKey: 0 }) }))
afterEach(() => vi.unstubAllGlobals())

it('takes over the stock Tally sent, after saying what it is', async () => {
  const onChanged = vi.fn()
  mockApi({
    'GET /v1/connections/tally/sent': () =>
      jsonResponse({ stock: { receivedAt: '2026-12-28T05:00:00Z', rowCount: 2 }, orders: null }),
    'POST /v1/connections/tally/stock': () => jsonResponse({ items: 2, leftOut: 0 }, 201),
    'GET /v1/signals': () => jsonResponse({ stock: null }),
  })
  render(<TallyStock onChanged={onChanged} />)
  expect(await screen.findByText(/Tally sent 2 items on 28 December 2026/)).toBeInTheDocument()
  expect(onChanged).not.toHaveBeenCalled()
  fireEvent.click(screen.getByTestId('tally-stock-add'))
  expect(await screen.findByTestId('tally-stock-done')).toHaveTextContent('2 items counted.')
  expect(onChanged).toHaveBeenCalledOnce()
})

it('says when Tally has sent none', async () => {
  mockApi({
    'GET /v1/connections/tally/sent': () => jsonResponse({ stock: null, orders: null }),
  })
  render(<TallyStock onChanged={vi.fn()} />)
  expect(await screen.findByText('Tally has sent no stock yet.')).toBeInTheDocument()
})
