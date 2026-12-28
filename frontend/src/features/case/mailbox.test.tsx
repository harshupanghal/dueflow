import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import { MailboxMessages } from './MailboxMessages'

vi.mock('../../api/session', () => ({ useSession: () => ({ sessionKey: 0 }) }))
afterEach(() => vi.unstubAllGlobals())
const PATH = '/v1/cases/c1/mailbox'
const connected = () => jsonResponse({ connections: [{ kind: 'mailbox' }], available: [] })
const message = (messageId: number, tooLarge = false) => ({
  messageId,
  senderAddress: 'ana@kaveri.example.test',
  subject: `Letter ${messageId}`,
  sent: 'Sat, 05 Dec 2026 10:00:00 +0530',
  tooLarge,
})

it('looks only when asked, and hands over the chosen message as a file', async () => {
  const { calls } = mockApi({
    'GET /v1/connections': connected,
    [`GET ${PATH}`]: () =>
      jsonResponse({ messages: [message(7), message(3, true)], hasContacts: true }),
    [`GET ${PATH}/7`]: () => new Response('From: ana'),
  })
  const onOpened = vi.fn<(file: File) => void>()
  render(<MailboxMessages caseId="c1" busy={false} onOpened={onOpened} />)
  const look = await screen.findByTestId('mailbox-look')
  expect(calls.map((c) => c.path)).toEqual(['/v1/connections'])
  fireEvent.click(look)
  expect(await screen.findByRole('button', { name: 'Letter 3' })).toBeDisabled()
  fireEvent.click(screen.getByRole('button', { name: 'Letter 7' }))
  await vi.waitFor(() => expect(onOpened).toHaveBeenCalledOnce())
  expect(onOpened.mock.calls[0][0].name).toBe('7.eml')
})

it.each([
  [{ messages: [], hasContacts: false }, /no saved contact yet/],
  [{ messages: [], hasContacts: true }, /last 180 days/],
])('says why there is nothing', async (body, words) => {
  mockApi({ 'GET /v1/connections': connected, [`GET ${PATH}`]: () => jsonResponse(body) })
  render(<MailboxMessages caseId="c1" busy={false} onOpened={() => undefined} />)
  fireEvent.click(await screen.findByTestId('mailbox-look'))
  expect(await screen.findByText(words)).toBeInTheDocument()
})

it('shows what the mail server said, and is not there without a mailbox', async () => {
  mockApi({
    'GET /v1/connections': connected,
    [`GET ${PATH}`]: () => errorResponse(409, 'conflict', 'The mailbox could not be reached.'),
  })
  const { unmount } = render(<MailboxMessages caseId="c1" busy={false} onOpened={vi.fn()} />)
  fireEvent.click(await screen.findByTestId('mailbox-look'))
  expect(await screen.findByText('The mailbox could not be reached.')).toBeInTheDocument()
  unmount()
  const { fn } = mockApi({
    'GET /v1/connections': () => jsonResponse({ connections: [], available: [] }),
  })
  render(<MailboxMessages caseId="c1" busy={false} onOpened={vi.fn()} />)
  await vi.waitFor(() => expect(fn).toHaveBeenCalled())
  expect(screen.queryByTestId('mailbox-look')).not.toBeInTheDocument()
})
