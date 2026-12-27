import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApprovalPanel } from './ApprovalPanel'
import { ChecksPanel } from './ChecksPanel'
import { DocumentsPanel } from './DocumentsPanel'
import { ValuesPanel } from './ValuesPanel'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import type { ApprovalPreview, CaseSummary, ValueItem } from '../../api/types'

afterEach(() => vi.unstubAllGlobals())

function makeCase(over: Partial<CaseSummary> = {}): CaseSummary {
  return {
    caseId: 'c1',
    caseNumber: 'C-0001',
    buyerId: 'b1',
    poReference: 'PO-100',
    state: 'values-review',
    contentVersion: 2,
    allowedActions: ['edit-values', 'upload-documents', 'run-extraction'],
    documents: [],
    ...over,
  }
}

const PO_QTY: ValueItem = {
  fieldKey: 'po.line.L1.quantity',
  proposedValue: '100',
  currentValue: null,
  status: 'unconfirmed',
  moneyAffecting: true,
  confidence: 0.92,
  valueVersion: 1,
  source: { documentId: 'd1', page: 1, quotedText: 'Quantity: 100 units' },
}
const INV_QTY: ValueItem = {
  fieldKey: 'invoice.line.L1.quantity',
  proposedValue: null,
  currentValue: null,
  status: 'unresolved',
  moneyAffecting: true,
  confidence: null,
  valueVersion: 1,
}

describe('values panel', () => {
  it('shows an unconfirmed value as proposed, never as confirmed, with its source', async () => {
    mockApi({ 'GET /v1/cases/c1/values': () => jsonResponse({ items: [PO_QTY] }) })
    render(<ValuesPanel caseData={makeCase()} onChanged={() => undefined} />)
    const row = await screen.findByTestId('value-row-po.line.L1.quantity')
    expect(within(row).getByTestId('value-status')).toHaveTextContent('Unconfirmed')
    expect(within(row).getByText(/Proposed, not confirmed: 100/)).toBeInTheDocument()
    expect(within(row).queryByTestId('value-current-po.line.L1.quantity')).toBeNull()
    expect(within(row).getByTestId('value-source-po.line.L1.quantity')).toHaveTextContent(
      'Quantity: 100 units',
    )
    expect(row).toHaveTextContent('page 1')
  })

  it('shows "unresolved" with no guessed value and offers manual entry', async () => {
    const { calls } = mockApi({
      'GET /v1/cases/c1/values': () => jsonResponse({ items: [INV_QTY] }),
      'PUT /v1/cases/c1/values/invoice.line.L1.quantity': () => jsonResponse({}),
    })
    render(<ValuesPanel caseData={makeCase()} onChanged={() => undefined} />)
    const row = await screen.findByTestId('value-row-invoice.line.L1.quantity')
    expect(within(row).getByTestId('value-status')).toHaveTextContent('Unresolved')
    expect(row).toHaveTextContent('Unresolved: we could not read this reliably')
    expect(within(row).queryByTestId('value-confirm-invoice.line.L1.quantity')).toBeNull()
    const user = userEvent.setup()
    await user.type(within(row).getByTestId('value-input-invoice.line.L1.quantity'), '120')
    await user.click(within(row).getByTestId('value-save-invoice.line.L1.quantity'))
    await waitFor(() => expect(calls.some((c) => c.method === 'PUT')).toBe(true))
    const put = calls.find((c) => c.method === 'PUT')!
    expect(JSON.parse(put.init.body as string)).toEqual({
      action: 'enter',
      value: '120',
      valueVersion: 1,
    })
  })

  it('confirms with the value version it loaded and reloads afterwards', async () => {
    let status = 'unconfirmed'
    const { calls } = mockApi({
      'GET /v1/cases/c1/values': () =>
        jsonResponse({
          items: [{ ...PO_QTY, status, currentValue: status === 'confirmed' ? '100' : null }],
        }),
      'PUT /v1/cases/c1/values/po.line.L1.quantity': () => {
        status = 'confirmed'
        return jsonResponse({})
      },
    })
    const onChanged = vi.fn()
    render(<ValuesPanel caseData={makeCase()} onChanged={onChanged} />)
    await userEvent.click(await screen.findByTestId('value-confirm-po.line.L1.quantity'))
    expect(await screen.findByTestId('value-current-po.line.L1.quantity')).toHaveTextContent('100')
    expect(screen.getByTestId('value-status')).toHaveTextContent('Confirmed')
    const put = calls.find((c) => c.method === 'PUT')!
    expect(JSON.parse(put.init.body as string)).toMatchObject({
      action: 'confirm',
      valueVersion: 1,
    })
    expect(onChanged).toHaveBeenCalled()
  })

  it('shows the conflict message when someone else changed the value', async () => {
    mockApi({
      'GET /v1/cases/c1/values': () => jsonResponse({ items: [PO_QTY] }),
      'PUT /v1/cases/c1/values/po.line.L1.quantity': () =>
        errorResponse(409, 'version_conflict', 'A newer version exists.', { currentVersion: 2 }),
    })
    render(<ValuesPanel caseData={makeCase()} onChanged={() => undefined} />)
    await userEvent.click(await screen.findByTestId('value-confirm-po.line.L1.quantity'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('A newer version exists.')
  })

  it('is read-only when the case does not allow editing values', async () => {
    mockApi({ 'GET /v1/cases/c1/values': () => jsonResponse({ items: [PO_QTY] }) })
    render(<ValuesPanel caseData={makeCase({ allowedActions: [] })} onChanged={() => undefined} />)
    await screen.findByTestId('value-row-po.line.L1.quantity')
    expect(screen.queryByTestId('value-confirm-po.line.L1.quantity')).toBeNull()
    expect(screen.queryByTestId('value-save-po.line.L1.quantity')).toBeNull()
  })

  it('says so when there are no values yet', async () => {
    mockApi({ 'GET /v1/cases/c1/values': () => jsonResponse({ items: [] }) })
    render(<ValuesPanel caseData={makeCase()} onChanged={() => undefined} />)
    expect(await screen.findByTestId('values-empty')).toBeInTheDocument()
  })
})

const RUN = {
  checkRunId: 'r1',
  stale: false,
  results: [
    {
      ruleId: 'po_invoice_quantity',
      lineRef: 'L1',
      outcome: 'fail',
      comparedValues: { difference: '20' },
    },
  ],
}
const EXCEPTION = {
  exceptionId: 'e1',
  statements: [
    {
      text: 'Invoice quantity is 20 above the PO.',
      sources: [{ documentId: 'd1', page: 1, quotedText: 'Quantity: 120 units' }],
    },
  ],
}

describe('checks panel', () => {
  const base = {
    'GET /v1/cases/c1/exceptions': () => jsonResponse({ items: [EXCEPTION] }),
  }

  it('shows a failed row with its difference and the cited statement', async () => {
    mockApi({ ...base, 'GET /v1/cases/c1/checks': () => jsonResponse(RUN) })
    render(
      <ChecksPanel caseData={makeCase({ state: 'checks-complete' })} onChanged={() => undefined} />,
    )
    const row = await screen.findByTestId('check-row-L1')
    expect(within(row).getByTestId('check-outcome')).toHaveTextContent('Fail')
    expect(row).toHaveTextContent('difference 20')
    expect(await screen.findByTestId('exception')).toHaveTextContent('Quantity: 120 units')
  })

  it('marks stale results', async () => {
    mockApi({ ...base, 'GET /v1/cases/c1/checks': () => jsonResponse({ ...RUN, stale: true }) })
    render(<ChecksPanel caseData={makeCase()} onChanged={() => undefined} />)
    expect(await screen.findByTestId('checks-stale')).toBeInTheDocument()
  })

  it('lists what blocks the run and keeps the button usable again', async () => {
    mockApi({
      'GET /v1/cases/c1/checks': () => errorResponse(404, 'not_found', 'none'),
      'GET /v1/cases/c1/exceptions': () => jsonResponse({ items: [] }),
      'POST /v1/cases/c1/checks': () =>
        errorResponse(409, 'checks_blocked', 'blocked', {
          unconfirmedFields: ['invoice.line.L1.quantity'],
          unmatchedLines: ['L2'],
        }),
    })
    render(
      <ChecksPanel
        caseData={makeCase({ allowedActions: ['run-checks'] })}
        onChanged={() => undefined}
      />,
    )
    expect(await screen.findByTestId('checks-empty')).toBeInTheDocument()
    await userEvent.click(screen.getByTestId('run-checks-button'))
    const blocked = await screen.findByTestId('checks-blocked')
    expect(blocked).toHaveTextContent('Invoice line L1 quantity')
    expect(blocked).toHaveTextContent('Match line L2')
    expect(screen.getByTestId('run-checks-button')).toBeEnabled()
  })

  it('hides the run button when the case does not allow it', async () => {
    mockApi({ ...base, 'GET /v1/cases/c1/checks': () => jsonResponse(RUN) })
    render(<ChecksPanel caseData={makeCase({ allowedActions: [] })} onChanged={() => undefined} />)
    await screen.findByTestId('check-row-L1')
    expect(screen.queryByTestId('run-checks-button')).toBeNull()
  })
})

const DRAFT = {
  draftId: 'dr1',
  subject: 'Quantity difference on PO-100',
  body: 'Invoice quantity is 20 above the PO.',
  draftVersion: 1,
  status: 'draft',
}
const PREVIEW: ApprovalPreview = {
  approvalId: 'a1',
  status: 'requested',
  subject: DRAFT.subject,
  body: DRAFT.body,
  contentHash: 'h'.repeat(64),
  caseContentVersion: 5,
  selectedContactId: 'ct1',
  candidateContacts: [{ contactId: 'ct1', name: 'Ana Rao', email: 'ana@globex.example.test' }],
  warnings: [{ code: 'contact_new_or_changed', effect: 'informs', requiresAddressCheck: true }],
}

describe('approval panel', () => {
  const awaiting = makeCase({
    state: 'awaiting-approval',
    allowedActions: ['view-approval', 'approve', 'reject-approval'],
  })
  const routes = (preview = PREVIEW) => ({
    'GET /v1/cases/c1/drafts': () => jsonResponse({ items: [DRAFT] }),
    'GET /v1/buyers': () => jsonResponse({ items: [] }),
    'GET /v1/approvals': () => jsonResponse({ items: [{ approvalId: 'a1', caseId: 'c1' }] }),
    'GET /v1/approvals/a1': () => jsonResponse(preview),
  })

  it('never shows Approve to someone who is not the Owner', async () => {
    mockApi(routes())
    render(
      <ApprovalPanel
        caseData={makeCase({ state: 'awaiting-approval', allowedActions: ['view-approval'] })}
        onChanged={() => undefined}
      />,
    )
    expect(await screen.findByTestId('waiting-for-owner')).toBeInTheDocument()
    expect(screen.queryByTestId('open-approval-button')).toBeNull()
    expect(screen.queryByTestId('approve-button')).toBeNull()
  })

  it('requires the address check, then approves once with one Idempotency-Key', async () => {
    const { calls } = mockApi({
      ...routes(),
      'POST /v1/approvals/a1/approve': () => jsonResponse({ status: 'approved' }, 202),
    })
    const onChanged = vi.fn()
    render(<ApprovalPanel caseData={awaiting} onChanged={onChanged} />)
    const user = userEvent.setup()
    await user.click(await screen.findByTestId('open-approval-button'))
    expect(await screen.findByTestId('preview-body')).toHaveTextContent('20 above the PO')
    expect(screen.getByTestId('approve-address')).toHaveTextContent('ana@globex.example.test')
    expect(screen.getByTestId('approve-button')).toBeDisabled()
    await user.click(screen.getByTestId('approve-address-check'))
    expect(screen.getByTestId('approve-button')).toBeEnabled()
    await user.click(screen.getByTestId('approve-button'))
    await waitFor(() => expect(onChanged).toHaveBeenCalled())
    const posts = calls.filter((c) => c.path === '/v1/approvals/a1/approve')
    expect(posts).toHaveLength(1)
    const headers = posts[0].init.headers as Record<string, string>
    expect(headers['Idempotency-Key']).toMatch(/^[0-9a-f-]{36}$/)
    expect(JSON.parse(posts[0].init.body as string)).toEqual({
      selectedContactId: 'ct1',
      contentHash: PREVIEW.contentHash,
      caseContentVersion: 5,
      addressChecked: true,
    })
  })

  it('blocks approval while the checks are stale', async () => {
    mockApi(
      routes({
        ...PREVIEW,
        warnings: [{ code: 'checks_stale', effect: 'blocks' }],
      }),
    )
    render(<ApprovalPanel caseData={awaiting} onChanged={() => undefined} />)
    await userEvent.click(await screen.findByTestId('open-approval-button'))
    expect(await screen.findByTestId('approve-block-checks_stale')).toBeInTheDocument()
    expect(screen.getByTestId('approve-button')).toBeDisabled()
  })

  it('shows the Owner each attached file, with a way to open it', async () => {
    mockApi(
      routes({
        ...PREVIEW,
        attachments: [{ documentId: 'd2', name: 'invoice.pdf', sizeBytes: 2_621_440 }],
      }),
    )
    render(<ApprovalPanel caseData={awaiting} onChanged={() => undefined} />)
    await userEvent.click(await screen.findByTestId('open-approval-button'))
    const files = await screen.findByRole('list', { name: 'Attached files' })
    expect(files).toHaveTextContent('invoice.pdf, 2.5 MB')
    expect(within(files).getByRole('link', { name: 'Download invoice.pdf' })).toHaveAttribute(
      'href',
      '/v1/documents/d2',
    )
  })

  it('attaches the documents a person ticks, and asks to save before requesting approval', async () => {
    let draft: Record<string, unknown> = DRAFT
    const { calls } = mockApi({
      'GET /v1/cases/c1/drafts': () => jsonResponse({ items: [draft] }),
      'GET /v1/buyers': () => jsonResponse({ items: [] }),
      'PUT /v1/drafts/dr1': () => {
        draft = { ...DRAFT, draftVersion: 2, attachmentDocumentIds: ['d2'] }
        return jsonResponse(draft)
      },
    })
    const file = { documentType: 'po', pageCount: 1, sizeBytes: 900 }
    render(
      <ApprovalPanel
        caseData={makeCase({
          state: 'checks-complete',
          allowedActions: ['create-draft', 'request-approval'],
          documents: [
            { ...file, documentId: 'd1', name: 'po.pdf' },
            { ...file, documentId: 'd2', name: 'invoice.pdf' },
          ],
        })}
        onChanged={() => undefined}
      />,
    )
    const user = userEvent.setup()
    await user.click(await screen.findByRole('checkbox', { name: 'invoice.pdf, 1 KB' }))
    expect(screen.getByTestId('request-approval-button')).toBeDisabled()
    await user.click(screen.getByTestId('save-draft-button'))
    await waitFor(() => expect(screen.getByTestId('request-approval-button')).toBeEnabled())
    const put = calls.find((c) => c.method === 'PUT')!
    expect(JSON.parse(put.init.body as string)).toMatchObject({ attachmentDocumentIds: ['d2'] })
    expect(screen.getByRole('checkbox', { name: 'invoice.pdf, 1 KB' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'po.pdf, 1 KB' })).not.toBeChecked()
  })

  it('rejects with a reason', async () => {
    const { calls } = mockApi({
      ...routes(),
      'POST /v1/approvals/a1/reject': () => jsonResponse({ status: 'rejected' }),
    })
    render(<ApprovalPanel caseData={awaiting} onChanged={() => undefined} />)
    const user = userEvent.setup()
    await user.click(await screen.findByTestId('open-approval-button'))
    await screen.findByTestId('approve-dialog')
    expect(screen.getByTestId('reject-button')).toBeDisabled()
    await user.type(screen.getByTestId('reject-reason'), 'Wrong buyer')
    await user.click(screen.getByTestId('reject-button'))
    await waitFor(() => expect(calls.some((c) => c.path === '/v1/approvals/a1/reject')).toBe(true))
  })

  it('creates a draft from the exceptions and requests approval', async () => {
    let drafts: unknown[] = []
    const { calls } = mockApi({
      'GET /v1/cases/c1/drafts': () => jsonResponse({ items: drafts }),
      'GET /v1/buyers': () =>
        jsonResponse({
          items: [
            {
              buyerId: 'b1',
              name: 'Globex',
              contacts: [{ contactId: 'ct1', name: 'Ana', email: 'a@g.test' }],
            },
          ],
        }),
      'GET /v1/cases/c1/exceptions': () => jsonResponse({ items: [EXCEPTION] }),
      'POST /v1/cases/c1/drafts': () => {
        drafts = [DRAFT]
        return jsonResponse(DRAFT, 201)
      },
      'POST /v1/drafts/dr1/approval-requests': () =>
        jsonResponse({ approvalId: 'a9', status: 'requested' }, 201),
    })
    const checksDone = makeCase({
      state: 'checks-complete',
      allowedActions: ['create-draft', 'request-approval'],
    })
    render(<ApprovalPanel caseData={checksDone} onChanged={() => undefined} />)
    const user = userEvent.setup()
    await user.click(await screen.findByTestId('create-draft-button'))
    expect(await screen.findByTestId('draft-subject')).toHaveValue(DRAFT.subject)
    await user.click(screen.getByTestId('request-approval-button'))
    await waitFor(() =>
      expect(calls.some((c) => c.path === '/v1/drafts/dr1/approval-requests')).toBe(true),
    )
    const create = calls.find((c) => c.method === 'POST' && c.path === '/v1/cases/c1/drafts')!
    expect(JSON.parse(create.init.body as string)).toEqual({ exceptionIds: ['e1'] })
  })
})

describe('documents panel', () => {
  it('polls a running extraction until it finishes', async () => {
    let polls = 0
    mockApi({
      'POST /v1/cases/c1/extractions': () =>
        jsonResponse({ jobId: 'j1', status: 'queued', failureReason: null }, 202),
      'GET /v1/jobs/j1': () => {
        polls += 1
        return jsonResponse({
          jobId: 'j1',
          status: polls < 2 ? 'running' : 'succeeded',
          failureReason: null,
        })
      },
    })
    const onChanged = vi.fn()
    render(
      <DocumentsPanel
        caseData={makeCase({ state: 'documents-ready' })}
        onChanged={onChanged}
        pollMs={10}
      />,
    )
    await userEvent.click(screen.getByTestId('extract-button'))
    expect(screen.getByTestId('extract-button')).toBeDisabled()
    await waitFor(() =>
      expect(screen.getByTestId('job-status')).toHaveTextContent('Extraction finished.'),
    )
    expect(onChanged).toHaveBeenCalled()
  })

  it('shows a failed extraction in plain words', async () => {
    mockApi({
      'POST /v1/cases/c1/extractions': () =>
        jsonResponse({ jobId: 'j1', status: 'failed', failureReason: 'provider_unavailable' }, 202),
    })
    render(<DocumentsPanel caseData={makeCase()} onChanged={() => undefined} pollMs={10} />)
    await userEvent.click(screen.getByTestId('extract-button'))
    expect(await screen.findByTestId('job-status')).toHaveTextContent('Extraction failed')
  })

  it('uploads a PDF with its type and lists a refused file', async () => {
    const { calls } = mockApi({
      'POST /v1/cases/c1/documents': () =>
        jsonResponse(
          { accepted: [], refused: [{ name: 'a.pdf', reason: 'password_protected' }] },
          207,
        ),
    })
    const onChanged = vi.fn()
    render(<DocumentsPanel caseData={makeCase()} onChanged={onChanged} />)
    const user = userEvent.setup()
    const file = new File(['%PDF-1.4'], 'a.pdf', { type: 'application/pdf' })
    await user.upload(screen.getByTestId('upload-input-po'), file)
    await user.click(screen.getByTestId('upload-button-po'))
    expect(await screen.findByTestId('upload-refused-po')).toHaveTextContent(
      'protected by a password',
    )
    const form = calls[0].init.body as FormData
    expect(form.get('documentType')).toBe('po')
    expect((form.get('files') as File).name).toBe('a.pdf')
    expect(onChanged).toHaveBeenCalled()
  })

  it('disables uploads when the case does not allow them', () => {
    mockApi({})
    render(
      <DocumentsPanel caseData={makeCase({ allowedActions: [] })} onChanged={() => undefined} />,
    )
    expect(screen.getByTestId('upload-button-po')).toBeDisabled()
    expect(screen.queryByTestId('extract-button')).toBeNull()
  })
})
