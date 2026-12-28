import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import type { Connections } from '../../api/useConnections'
import ZohoReturnPage from '../../pages/ZohoReturnPage'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import { ConnectionsPanel } from './ConnectionsPanel'
import { leaveFor } from './leaveFor'

const session = vi.hoisted(() => ({ me: { allowedActions: ['manage-sources'] }, sessionKey: 0 }))
vi.mock('../../api/session', () => ({ useSession: () => session }))
vi.mock('./leaveFor', () => ({ leaveFor: vi.fn() }))
beforeEach(() => {
  session.me = { allowedActions: ['manage-sources'] }
})
afterEach(() => vi.unstubAllGlobals())

const zoho = {
  kind: 'zoho' as const,
  label: 'Vayuna Test Works',
  addedAt: '2026-12-28T05:00:00Z',
  lastUsedAt: null,
  lastProblem: null,
}
const view = (over: Partial<Connections> = {}): Connections => ({
  connections: [zoho],
  available: ['zoho'],
  ...over,
})
const sentBody = (init: RequestInit) => JSON.parse(init.body as string) as unknown

it('sends an Owner to Zoho to agree', async () => {
  mockApi({
    'GET /v1/connections': () => jsonResponse(view({ connections: [] })),
    'POST /v1/connections/zoho/sign-in': () => jsonResponse({ url: 'https://accounts.zoho.in/x' }),
  })
  render(<ConnectionsPanel />)
  fireEvent.click(await screen.findByRole('button', { name: 'Connect Zoho Books' }))
  await waitFor(() => expect(leaveFor).toHaveBeenCalledWith('https://accounts.zoho.in/x'))
})

it('says what went wrong last, offers another company, and removes after a question', async () => {
  const problem = 'Zoho Books takes no more requests for now.'
  const { calls } = mockApi({
    'GET /v1/connections': () =>
      jsonResponse(view({ connections: [{ ...zoho, lastProblem: problem }] })),
    'GET /v1/connections/zoho/organisations': () =>
      jsonResponse({
        companies: [
          { organisationId: '11', name: 'Vayuna Test Works' },
          { organisationId: '12', name: 'Second Company' },
        ],
      }),
    'PUT /v1/connections/zoho/organisation': () =>
      jsonResponse(view({ connections: [{ ...zoho, label: 'Second Company' }] })),
    'DELETE /v1/connections/zoho': () => jsonResponse(view({ connections: [] })),
  })
  render(<ConnectionsPanel />)
  expect(await screen.findByText(problem)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Use another company' }))
  const choice = await screen.findByTestId('zoho-company-choice')
  expect(choice).toHaveValue('11')
  fireEvent.change(choice, { target: { value: '12' } })
  expect(await screen.findByText(/Connected to Second Company/)).toBeInTheDocument()
  expect(sentBody(calls.find((c) => c.method === 'PUT')!.init)).toEqual({ organisationId: '12' })

  fireEvent.click(screen.getByRole('button', { name: 'Remove Zoho Books' }))
  const dialog = await screen.findByRole('dialog')
  fireEvent.click(within(dialog).getByRole('button', { name: 'Remove account' }))
  await waitFor(() => expect(screen.queryByText(/Connected to/)).not.toBeInTheDocument())
})

it('shows others what is connected without a way to change it', async () => {
  session.me = { allowedActions: [] }
  mockApi({ 'GET /v1/connections': () => jsonResponse(view()) })
  render(<ConnectionsPanel />)
  expect(await screen.findByText(/Connected to Vayuna Test Works/)).toBeInTheDocument()
  expect(screen.queryByRole('button')).not.toBeInTheDocument()
})

it('says so when the server is set up for none', async () => {
  mockApi({ 'GET /v1/connections': () => jsonResponse(view({ connections: [], available: [] })) })
  render(<ConnectionsPanel />)
  expect(await screen.findByTestId('no-connections')).toBeInTheDocument()
})

function comeBack(query: string) {
  render(
    <MemoryRouter initialEntries={[`/connect/zoho${query}`]}>
      <Routes>
        <Route path="/connect/zoho" element={<ZohoReturnPage />} />
        <Route path="/settings" element={<p>Settings page</p>} />
      </Routes>
    </MemoryRouter>,
  )
}

it('finishes the sign-in with what Zoho sent back', async () => {
  const { calls } = mockApi({ 'POST /v1/connections/zoho': () => jsonResponse(view(), 201) })
  comeBack('?code=c1&state=s1&location=us')
  expect(await screen.findByText('Settings page')).toBeInTheDocument()
  expect(sentBody(calls[0].init)).toEqual({ code: 'c1', state: 's1', location: 'us' })
})

it.each([
  ['?error=access_denied', 'Zoho Books was not connected.'],
  ['?code=c2&state=s2', 'Start again from Settings.'],
])('says when nothing was connected (%s)', async (query, words) => {
  mockApi({
    'POST /v1/connections/zoho': () => errorResponse(422, 'validation_failed', words),
  })
  comeBack(query)
  expect(await screen.findByRole('alert')).toHaveTextContent(words)
  expect(screen.getByRole('link', { name: 'Back to Settings' })).toBeInTheDocument()
})

it('tries the typed keys and keeps the form after a refusal', async () => {
  const answers = [
    errorResponse(422, 'validation_failed', 'Razorpay did not accept this key.'),
    jsonResponse(
      view({ connections: [{ ...zoho, kind: 'razorpay', label: 'the test account' }] }),
      201,
    ),
  ]
  const { calls } = mockApi({
    'GET /v1/connections': () => jsonResponse(view({ connections: [], available: ['razorpay'] })),
    'POST /v1/connections/razorpay': () => answers.shift()!,
  })
  render(<ConnectionsPanel />)
  fireEvent.click(await screen.findByTestId('connect-razorpay'))
  expect(await screen.findByTestId('key-save')).toBeDisabled()
  fireEvent.change(screen.getByTestId('key-keyId'), { target: { value: 'rzp_test_x' } })
  fireEvent.change(screen.getByTestId('key-keySecret'), { target: { value: 's' } })
  expect(screen.getByTestId('key-keySecret')).toHaveAttribute('type', 'password')
  fireEvent.click(screen.getByTestId('key-save'))
  expect(await screen.findByText('Razorpay did not accept this key.')).toBeInTheDocument()
  fireEvent.click(screen.getByTestId('key-save'))
  expect(await screen.findByText(/Connected to the test account/)).toBeInTheDocument()
  expect(sentBody(calls.find((c) => c.method === 'POST')!.init)).toEqual({
    keyId: 'rzp_test_x',
    keySecret: 's',
  })
})

it('shows the key for Tally once, and says whether Tally has sent something', async () => {
  const tally = { ...zoho, kind: 'tally' as const, label: 'the program beside Tally' }
  mockApi({
    'GET /v1/connections': () => jsonResponse(view({ connections: [], available: ['tally'] })),
    'POST /v1/connections/tally': () =>
      jsonResponse({ connections: [tally], available: ['tally'], key: 'c1.secret' }, 201),
  })
  render(<ConnectionsPanel />)
  fireEvent.click(await screen.findByRole('button', { name: 'Connect Tally' }))
  expect(screen.getByRole('link', { name: 'Download the program' })).toHaveAttribute(
    'href',
    '/v1/connections/tally/program',
  )
  fireEvent.click(screen.getByTestId('tally-key-make'))
  expect(await screen.findByTestId('tally-key')).toHaveValue('c1.secret')
  expect(screen.queryByTestId('tally-key-make')).not.toBeInTheDocument()
  expect(screen.getByText('The key is made. Tally has sent nothing yet.')).toBeInTheDocument()
})
