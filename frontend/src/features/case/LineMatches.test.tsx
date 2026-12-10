import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, mockApi } from '../../test/mockApi'
import { LineMatches } from './LineMatches'

afterEach(() => vi.unstubAllGlobals())

const listing = (invoiceRef: string) => ({
  items: [],
  poLines: [{ lineRef: '1', description: 'quantity 100' }],
  invoiceLines: [{ lineRef: invoiceRef, description: 'quantity 120' }],
  deliveryLines: [],
})

const view = (canEdit = true) =>
  render(<LineMatches caseId="c1" revision="1" canEdit={canEdit} onChanged={() => undefined} />)

describe('line matching', () => {
  it('sends the pairing a person chose', async () => {
    const { calls } = mockApi({
      'GET /v1/cases/c1/line-matches': () => jsonResponse(listing('A')),
      'PUT /v1/cases/c1/line-matches': () => jsonResponse({}),
    })
    view()
    await userEvent.selectOptions(await screen.findByTestId('match-invoice-1'), 'A')
    await userEvent.click(screen.getByRole('button', { name: 'Confirm match' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'PUT')).toBe(true))
    const sent = JSON.parse(String(calls.find((c) => c.method === 'PUT')?.init.body))
    expect(sent).toMatchObject({ poLineRef: '1', invoiceLineRef: 'A', status: 'confirmed' })
  })

  it('stays out of the way when the line numbers agree', async () => {
    mockApi({ 'GET /v1/cases/c1/line-matches': () => jsonResponse(listing('1')) })
    view()
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(screen.queryByTestId('line-matches')).toBeNull()
  })
})
