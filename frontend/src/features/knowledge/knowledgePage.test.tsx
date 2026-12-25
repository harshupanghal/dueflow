import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../../api/session'
import KnowledgePage from '../../pages/KnowledgePage'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import type { Library, LibraryDocument, SearchAnswer } from './types'

afterEach(() => vi.unstubAllGlobals())

const ME = { userId: 'u1', email: 'o@a.test', role: 'owner', workspaceId: 'w1', csrfToken: 'c' }
const WAITING: LibraryDocument = {
  documentId: 'd1',
  title: 'Incoming inspection',
  kind: 'procedure',
  audience: 'everyone',
  fileName: 'sop.pdf',
  pageCount: 3,
  unreadPages: [2],
  state: 'waiting',
  addedOn: '2026-01-02',
  addedBy: 'a@a.test',
  approvedOn: null,
  approvedBy: null,
  replacesCurrent: true,
}
const APPROVED: LibraryDocument = {
  ...WAITING,
  unreadPages: [],
  state: 'approved',
  approvedOn: '2026-01-03',
  approvedBy: 'o@a.test',
  replacesCurrent: false,
}
const LIBRARY: Library = {
  documents: [WAITING],
  allowedActions: ['add', 'approve', 'remove'],
  audiences: ['everyone', 'owners'],
}
const FOUND: SearchAnswer = {
  documents: [
    {
      documentId: 'd1',
      title: 'Incoming inspection',
      kind: 'procedure',
      page: 3,
      pageCount: 3,
      approvedOn: '2026-01-03',
      quote: [
        { text: 'Check ', found: false },
        { text: 'hardness', found: true },
      ],
    },
  ],
  resolutions: [
    {
      caseId: 'k1',
      caseNumber: 'C-0001',
      buyerName: 'Zenith',
      invoiceNumber: 'INV-1',
      issue: [{ text: 'Quantity differs', found: false }],
      outcome: 'buyer-accepted',
      note: [{ text: 'hardness report sent', found: false }],
      resolvedOn: '2026-01-04',
    },
  ],
  notFound: ['forklift'],
  searched: { documents: 1, unreadPages: 0, resolutions: 2 },
}

type Routes = Parameters<typeof mockApi>[0]

async function open(library: Library = LIBRARY, routes: Routes = {}) {
  const { calls } = mockApi({
    'GET /v1/me': () => jsonResponse(ME),
    'GET /v1/knowledge/documents': () => jsonResponse(library),
    ...routes,
  })
  render(
    <MemoryRouter>
      <SessionProvider>
        <KnowledgePage />
      </SessionProvider>
    </MemoryRouter>,
  )
  await screen.findByTestId('document-add')
  return calls
}

function ask(question: string) {
  fireEvent.change(screen.getByTestId('knowledge-question'), { target: { value: question } })
  fireEvent.click(screen.getByTestId('knowledge-search'))
}

describe('knowledge page', () => {
  it('quotes each source with its page and marks the words asked for', async () => {
    const calls = await open(LIBRARY, { 'POST /v1/knowledge/search': () => jsonResponse(FOUND) })
    expect(screen.getByTestId('knowledge-search')).toBeDisabled()
    ask('hardness forklift')
    const passage = await screen.findByTestId('passage-found')
    expect(passage).toHaveTextContent('Check hardness')
    expect(passage).toHaveTextContent('procedure, page 3 of 3, approved 2026-01-03')
    expect(within(passage).getByText('hardness').tagName).toBe('MARK')
    expect(within(passage).getByRole('link')).toHaveAttribute(
      'href',
      '/v1/knowledge/documents/d1/file',
    )
    const resolution = screen.getByTestId('resolution-found')
    expect(resolution).toHaveTextContent('Buyer accepted: hardness report sent')
    expect(within(resolution).getByRole('link')).toHaveAttribute('href', '/cases/k1')
    expect(screen.getByTestId('words-not-found')).toHaveTextContent('forklift')
    expect(screen.queryByTestId('nothing-found')).toBeNull()
    const sent = calls.find((c) => c.path === '/v1/knowledge/search')
    expect(JSON.parse(String(sent?.init.body))).toEqual({ question: 'hardness forklift' })
  })

  it('says that nothing covers the question and what was searched', async () => {
    const none: SearchAnswer = {
      documents: [],
      resolutions: [],
      notFound: ['leave'],
      searched: { documents: 0, unreadPages: 2, resolutions: 1 },
    }
    await open(LIBRARY, { 'POST /v1/knowledge/search': () => jsonResponse(none) })
    ask('leave')
    expect(await screen.findByTestId('nothing-found')).toBeVisible()
    expect(screen.getByTestId('searched')).toHaveTextContent(
      'Searched 0 approved documents and 1 past resolution. 2 pages had no readable text and could be missed.',
    )
  })

  it('shows a refused question and clears the earlier answer', async () => {
    let refuse = false
    await open(LIBRARY, {
      'POST /v1/knowledge/search': () =>
        refuse ? errorResponse(422, 'validation_failed', 'Type a few words.') : jsonResponse(FOUND),
    })
    ask('hardness')
    await screen.findByTestId('passage-found')
    refuse = true
    ask('the')
    expect(await screen.findByTestId('error-message')).toHaveTextContent('Type a few words.')
    expect(screen.queryByTestId('passage-found')).toBeNull()
  })

  it('approves a document after saying that it replaces the current one', async () => {
    await open(LIBRARY, {
      'POST /v1/knowledge/documents/d1/approval': () =>
        jsonResponse({ ...LIBRARY, documents: [APPROVED] }),
    })
    const item = screen.getByTestId('company-document')
    expect(item).toHaveTextContent('Waiting for approval')
    expect(item).toHaveTextContent('No text could be read on page 2')
    fireEvent.click(screen.getByTestId('document-approve'))
    const dialog = await screen.findByRole('dialog')
    expect(dialog).toHaveTextContent('in place of the approved document of the same title')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Approve' }))
    await waitFor(() =>
      expect(screen.getByTestId('company-document')).toHaveTextContent(
        'Approved 2026-01-03 by o@a.test.',
      ),
    )
    expect(screen.queryByTestId('document-approve')).toBeNull()
  })

  it('removes a document only after a confirmation', async () => {
    const calls = await open(LIBRARY, {
      'DELETE /v1/knowledge/documents/d1': () => jsonResponse({ ...LIBRARY, documents: [] }),
    })
    fireEvent.click(screen.getByTestId('tab-documents'))
    fireEvent.click(screen.getByTestId('document-remove'))
    const dialog = await screen.findByRole('dialog')
    expect(calls.some((c) => c.method === 'DELETE')).toBe(false)
    fireEvent.click(within(dialog).getByRole('button', { name: 'Remove document' }))
    expect(await screen.findByTestId('library-empty')).toBeVisible()
  })

  it('offers only what the backend allows', async () => {
    await open({ documents: [WAITING], allowedActions: ['add'], audiences: ['everyone'] })
    expect(screen.queryByTestId('document-approve')).toBeNull()
    expect(screen.queryByTestId('document-remove')).toBeNull()
    fireEvent.click(screen.getByTestId('document-add'))
    const audience = screen.getByTestId('document-audience')
    expect(within(audience).getAllByRole('option')).toHaveLength(1)
  })

  it('adds a document and keeps what was typed when it is refused', async () => {
    let refuse = true
    await open(
      { ...LIBRARY, documents: [] },
      {
        'POST /v1/knowledge/documents': () =>
          refuse
            ? errorResponse(422, 'validation_failed', 'No text could be read in this file.')
            : jsonResponse(LIBRARY, 201),
      },
    )
    fireEvent.click(screen.getByTestId('tab-documents'))
    fireEvent.click(screen.getByTestId('document-add'))
    fireEvent.change(screen.getByTestId('document-title'), { target: { value: 'Inspection' } })
    fireEvent.submit(screen.getByTestId('document-form'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('No text could be read')
    expect(screen.getByTestId('document-title')).toHaveValue('Inspection')
    refuse = false
    fireEvent.submit(screen.getByTestId('document-form'))
    expect(await screen.findByTestId('company-document')).toBeVisible()
    await waitFor(() => expect(screen.queryByTestId('document-form')).toBeNull())
  })
})
