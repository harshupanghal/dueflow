import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import type { Call } from '../../test/mockApi'
import { EmailFileImport } from './EmailFileImport'
import type { EmailView } from './EmailFileImport'

vi.mock('../../api/session', () => ({ useSession: () => ({ sessionKey: 0 }) }))
afterEach(() => vi.unstubAllGlobals())

const EMAIL: EmailView = {
  senderName: 'Ana Rao',
  senderAddress: 'ana@globex.example.test',
  senderIsContact: true,
  subject: 'Invoice INV-1',
  sentAt: '2026-03-01T10:00:00+05:30',
  text: 'The quantity is wrong.',
  earlier: 'On Monday you wrote:\n> Hello',
  attachments: [
    { index: 0, name: 'grn.pdf', sizeBytes: 2048, refused: null },
    { index: 1, name: 'macro.docm', sizeBytes: 9000, refused: 'unsupported' },
  ],
}
const FILE = new File(['x'], 'mail.eml')

function open(email: EmailView | Response, added: unknown, longest = 5000) {
  const api = mockApi({
    'GET /v1/connections': () => jsonResponse({ connections: [], available: [] }),
    'POST /v1/cases/c1/email-file': () => (email instanceof Response ? email : jsonResponse(email)),
    'POST /v1/cases/c1/email-file/documents': () => jsonResponse(added, 207),
  })
  const onAddText = vi.fn().mockResolvedValue(undefined)
  const onDone = vi.fn()
  render(
    <EmailFileImport
      caseId="c1"
      textLabel="The buyer's reply"
      longest={longest}
      onAddText={onAddText}
      onDone={onDone}
    />,
  )
  return { ...api, onAddText, onDone }
}

const posted = (calls: Call[]) => calls.filter((c) => c.method === 'POST')

const choose = async () => {
  await userEvent.click(screen.getByTestId('email-file-open'))
  await userEvent.upload(screen.getByTestId('email-file'), FILE)
}

describe('reading a saved email', () => {
  it('shows what is in it and adds only what a person chose', async () => {
    const { calls, onAddText, onDone } = open(EMAIL, { accepted: [{}], refused: [] })
    await choose()
    expect(await screen.findByTestId('email-text')).toHaveValue(
      'From: Ana Rao <ana@globex.example.test>\nDate: 2026-03-01T10:00:00+05:30\nSubject: Invoice INV-1\n\nThe quantity is wrong.',
    )
    expect(screen.getByText(/a contact of this buyer/)).toBeVisible()
    expect(screen.getByText(/this file type is not accepted here/)).toBeVisible()
    expect(onAddText).not.toHaveBeenCalled()
    await userEvent.selectOptions(screen.getByTestId('email-attachment-0'), 'buyer-receipt')
    await userEvent.click(screen.getByTestId('email-add'))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(onAddText.mock.calls[0][0]).toContain('The quantity is wrong.')
    const sent = posted(calls)[1].init.body as FormData
    expect(sent.getAll('index')).toEqual(['0'])
    expect(sent.getAll('documentType')).toEqual(['buyer-receipt'])
    await waitFor(() => expect(screen.queryByTestId('email-review')).toBeNull())
  })

  it('warns about an unknown sender and can take the quoted messages too', async () => {
    const { calls, onAddText } = open({ ...EMAIL, senderIsContact: false }, {})
    await choose()
    expect(await screen.findByText(/is not a contact of this buyer/)).toBeVisible()
    await userEvent.click(screen.getByRole('button', { name: /earlier messages/ }))
    await userEvent.click(screen.getByTestId('email-add'))
    await waitFor(() => expect(onAddText).toHaveBeenCalled())
    expect(onAddText.mock.calls[0][0]).toContain('> Hello')
    expect(posted(calls)).toHaveLength(1)
  })

  it('refuses text that is too long and says why a file or an email was refused', async () => {
    open(EMAIL, { accepted: [], refused: [{ name: 'grn.pdf', reason: 'duplicate' }] }, 20)
    await choose()
    expect(await screen.findByText(/at most 20 fit/)).toBeVisible()
    expect(screen.getByTestId('email-add')).toBeDisabled()
    await userEvent.clear(screen.getByTestId('email-text'))
    await userEvent.selectOptions(screen.getByTestId('email-attachment-0'), 'other')
    await userEvent.click(screen.getByTestId('email-add'))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'grn.pdf: this file is already in the case',
    )
  })

  it('shows the reason when the file is no email', async () => {
    open(errorResponse(422, 'validation_failed', 'This is not a saved email (.eml).'), {})
    await choose()
    expect(await screen.findByRole('alert')).toHaveTextContent('not a saved email')
    expect(screen.queryByTestId('email-review')).toBeNull()
  })
})
