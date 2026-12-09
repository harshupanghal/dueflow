import { useCallback, useEffect, useState } from 'react'
import { api } from '../api/client'
import { useAction } from '../api/useAction'
import { ErrorLine } from '../components/Field'
import type {
  Approval,
  ApprovalPreview,
  Buyer,
  CaseException,
  CaseSummary,
  Draft,
} from '../api/types'

const BLOCK_TEXT: Record<string, string> = {
  checks_stale: 'The checks are out of date. Run them again before approving.',
  cited_value_unconfirmed: 'A value cited in this message is not confirmed.',
  content_changed: 'The case changed after this approval was requested.',
}

interface DialogProps {
  caseData: CaseSummary
  approvalId: string
  onDone: () => void
}

/** The Owner's last look: the exact message, the recipient and the address check. The
 *  Idempotency-Key is created once, when this dialog opens, so a double click sends once. */
function ApproveDialog({ approvalId, onDone }: DialogProps) {
  const [idempotencyKey] = useState(() => crypto.randomUUID())
  const [preview, setPreview] = useState<ApprovalPreview | null>(null)
  const [contactId, setContactId] = useState<string | null>(null)
  const [addressChecked, setAddressChecked] = useState(false)
  const [reason, setReason] = useState('')
  const { busy, error, run } = useAction()

  const load = useCallback(
    async (contact: string | null) => {
      const query = contact ? `?contactId=${encodeURIComponent(contact)}` : ''
      const p = await api.get<ApprovalPreview>(`/v1/approvals/${approvalId}${query}`)
      setPreview(p)
      setContactId(p.selectedContactId)
    },
    [approvalId],
  )

  useEffect(() => {
    load(null).catch(() => setPreview(null))
  }, [load])

  if (!preview) return <p role="status">Loading the message…</p>

  const blocking = preview.warnings.filter((w) => w.effect === 'blocks' || w.effect === 'withdraws')
  const needsCheck = preview.warnings.some((w) => w.requiresAddressCheck)
  const canApprove =
    !busy &&
    contactId !== null &&
    preview.contentHash !== '' &&
    blocking.length === 0 &&
    (!needsCheck || addressChecked)
  const recipient = preview.candidateContacts.find((c) => c.contactId === contactId)

  async function approve() {
    const result = await run(() =>
      api.post(
        `/v1/approvals/${approvalId}/approve`,
        {
          selectedContactId: contactId,
          contentHash: preview!.contentHash,
          caseContentVersion: preview!.caseContentVersion,
          addressChecked,
        },
        { 'Idempotency-Key': idempotencyKey },
      ),
    )
    if (result) onDone()
  }

  async function reject() {
    const result = await run(() => api.post(`/v1/approvals/${approvalId}/reject`, { reason }))
    if (result) onDone()
  }

  return (
    <div role="dialog" aria-label="Approve message" data-testid="approve-dialog">
      <h3>Message to send</h3>
      <p data-testid="preview-subject">
        <strong>{preview.subject}</strong>
      </p>
      <pre data-testid="preview-body" style={{ whiteSpace: 'pre-wrap' }}>
        {preview.body}
      </pre>
      <label htmlFor="approve-recipient">Send to</label>{' '}
      <select
        id="approve-recipient"
        data-testid="approve-recipient"
        value={contactId ?? ''}
        disabled={busy}
        onChange={(e) => {
          setAddressChecked(false)
          void load(e.target.value)
        }}
      >
        {contactId === null && <option value="">Choose a saved contact</option>}
        {preview.candidateContacts.map((c) => (
          <option key={c.contactId} value={c.contactId}>
            {c.name} ({c.email})
          </option>
        ))}
      </select>
      {recipient && <p data-testid="approve-address">Address: {recipient.email}</p>}
      {blocking.map((w) => (
        <p key={w.code} role="alert" data-testid={`approve-block-${w.code}`}>
          {BLOCK_TEXT[w.code] ?? 'This approval is blocked.'}
        </p>
      ))}
      {needsCheck && (
        <label>
          <input
            type="checkbox"
            data-testid="approve-address-check"
            checked={addressChecked}
            onChange={(e) => setAddressChecked(e.target.checked)}
          />{' '}
          I checked that this address is right. It is new or changed.
        </label>
      )}
      <ErrorLine message={error} />
      <div style={{ marginTop: 8 }}>
        <button
          type="button"
          data-testid="approve-button"
          disabled={!canApprove}
          onClick={() => void approve()}
        >
          {busy ? 'Sending…' : 'Approve and send'}
        </button>
      </div>
      <div style={{ marginTop: 8 }}>
        <label htmlFor="reject-reason">Reason for rejecting</label>{' '}
        <input
          id="reject-reason"
          data-testid="reject-reason"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />{' '}
        <button
          type="button"
          data-testid="reject-button"
          disabled={busy || reason.trim() === ''}
          onClick={() => void reject()}
        >
          Reject
        </button>
      </div>
    </div>
  )
}

interface Props {
  caseData: CaseSummary
  isOwner: boolean
  onChanged: () => void
}

export function ApprovalPanel({ caseData, isOwner, onChanged }: Props) {
  const [draft, setDraft] = useState<Draft | null>(null)
  const [subject, setSubject] = useState('')
  const [body, setBody] = useState('')
  const [contacts, setContacts] = useState<Buyer['contacts']>([])
  const [contactId, setContactId] = useState('')
  const [approvalId, setApprovalId] = useState<string | null>(null)
  const [open, setOpen] = useState(false)
  const { busy, error, run } = useAction()
  const actions = caseData.allowedActions

  const loadDraft = useCallback(async () => {
    const data = await api.get<{ items: Draft[] }>(`/v1/cases/${caseData.caseId}/drafts`)
    const latest = data.items[data.items.length - 1] ?? null
    setDraft(latest)
    if (latest) {
      setSubject(latest.subject)
      setBody(latest.body)
    }
  }, [caseData.caseId])

  useEffect(() => {
    loadDraft().catch(() => setDraft(null))
  }, [loadDraft, caseData.state])

  useEffect(() => {
    api
      .get<{ items: Buyer[] }>('/v1/buyers')
      .then((d) => {
        const buyer = d.items.find((b) => b.buyerId === caseData.buyerId)
        setContacts(buyer?.contacts ?? [])
      })
      .catch(() => setContacts([]))
  }, [caseData.buyerId])

  useEffect(() => {
    if (caseData.state !== 'awaiting-approval' || !isOwner) return
    api
      .get<{ items: (Approval & { caseId: string })[] }>('/v1/approvals')
      .then((d) =>
        setApprovalId(d.items.find((a) => a.caseId === caseData.caseId)?.approvalId ?? null),
      )
      .catch(() => setApprovalId(null))
  }, [caseData.state, caseData.caseId, isOwner])

  async function createDraft() {
    const created = await run(async () => {
      const ex = await api.get<{ items: CaseException[] }>(
        `/v1/cases/${caseData.caseId}/exceptions`,
      )
      return api.post<Draft>(`/v1/cases/${caseData.caseId}/drafts`, {
        exceptionIds: ex.items.map((e) => e.exceptionId),
        ...(contactId ? { proposedContactId: contactId } : {}),
      })
    })
    if (created) {
      await loadDraft()
      onChanged()
    }
  }

  async function saveDraft() {
    if (!draft) return
    const saved = await run(() =>
      api.put<Draft>(`/v1/drafts/${draft.draftId}`, {
        subject,
        body,
        draftVersion: draft.draftVersion,
        ...(draft.proposedContactId ? { proposedContactId: draft.proposedContactId } : {}),
      }),
    )
    if (saved) {
      await loadDraft()
      onChanged()
    }
  }

  async function requestApproval() {
    if (!draft) return
    const approval = await run(() =>
      api.post<Approval>(`/v1/drafts/${draft.draftId}/approval-requests`),
    )
    if (approval) {
      setApprovalId(approval.approvalId)
      onChanged()
    }
  }

  const awaiting = caseData.state === 'awaiting-approval'
  const canApprove = actions.includes('approve') && isOwner
  return (
    <section aria-labelledby="approval-heading" data-testid="approval-panel">
      <h2 id="approval-heading">Message and approval</h2>
      {caseData.state === 'sent' && (
        <p role="status" data-testid="approval-sent">
          The message was approved and sent.
        </p>
      )}
      {!draft && actions.includes('create-draft') && (
        <div>
          <label htmlFor="draft-contact">Proposed recipient</label>{' '}
          <select
            id="draft-contact"
            data-testid="draft-contact"
            value={contactId}
            onChange={(e) => setContactId(e.target.value)}
          >
            <option value="">No recipient yet</option>
            {(contacts ?? []).map((c) => (
              <option key={c.contactId} value={c.contactId}>
                {c.name} ({c.email})
              </option>
            ))}
          </select>{' '}
          <button
            type="button"
            data-testid="create-draft-button"
            disabled={busy}
            onClick={() => void createDraft()}
          >
            Draft message from the checks
          </button>
        </div>
      )}
      {draft && (
        <div data-testid="draft">
          <label htmlFor="draft-subject">Subject</label>
          <input
            id="draft-subject"
            data-testid="draft-subject"
            value={subject}
            disabled={awaiting || busy}
            onChange={(e) => setSubject(e.target.value)}
            style={{ display: 'block', width: '100%' }}
          />
          <label htmlFor="draft-body">Message</label>
          <textarea
            id="draft-body"
            data-testid="draft-body"
            rows={8}
            value={body}
            disabled={awaiting || busy}
            onChange={(e) => setBody(e.target.value)}
            style={{ display: 'block', width: '100%' }}
          />
          {!awaiting && caseData.state !== 'sent' && (
            <div style={{ marginTop: 8 }}>
              <button
                type="button"
                data-testid="save-draft-button"
                disabled={busy || (subject === draft.subject && body === draft.body)}
                onClick={() => void saveDraft()}
              >
                Save changes
              </button>{' '}
              {actions.includes('request-approval') && (
                <button
                  type="button"
                  data-testid="request-approval-button"
                  disabled={busy}
                  onClick={() => void requestApproval()}
                >
                  Request approval
                </button>
              )}
            </div>
          )}
        </div>
      )}
      {awaiting && !canApprove && (
        <p role="status" data-testid="waiting-for-owner">
          Waiting for the workspace Owner to review and approve this message.
        </p>
      )}
      {awaiting && canApprove && approvalId && !open && (
        <button type="button" data-testid="open-approval-button" onClick={() => setOpen(true)}>
          Review and approve
        </button>
      )}
      {awaiting && canApprove && approvalId && open && (
        <ApproveDialog
          caseData={caseData}
          approvalId={approvalId}
          onDone={() => {
            setOpen(false)
            onChanged()
          }}
        />
      )}
      <ErrorLine message={error} />
    </section>
  )
}
