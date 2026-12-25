import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useEffect, useState } from 'react'
import { api } from '../../api/client'
import type { Approval, CaseException, CaseSummary, Draft } from '../../api/types'
import { useAction } from '../../api/useAction'
import { readOnlyByScreenReader } from '../../theme/tokens'
import { Columns } from '../../components/Columns'
import { ErrorLine, Field } from '../../components/Field'
import { MessageRules } from './MessageRules'
import { ApproveDialog } from './ApproveDialog'
import { useDraft } from './useDraft'

interface Props {
  caseData: CaseSummary
  onChanged: () => void
}

export function ApprovalPanel({ caseData, onChanged }: Props) {
  const { draft, subject, setSubject, body, setBody, contacts, load } = useDraft(caseData)
  const [contactId, setContactId] = useState('')
  const [approvalId, setApprovalId] = useState<string | null>(null)
  const [open, setOpen] = useState(false)
  const { busy, error, run } = useAction()
  const actions = caseData.allowedActions
  const awaiting = caseData.state === 'awaiting-approval'
  // The backend offers `approve` only to someone who may approve.
  const canApprove = actions.includes('approve')

  useEffect(() => {
    if (!awaiting || !canApprove) return
    api
      .get<{ items: (Approval & { caseId: string })[] }>('/v1/approvals')
      .then((d) =>
        setApprovalId(d.items.find((a) => a.caseId === caseData.caseId)?.approvalId ?? null),
      )
      .catch(() => setApprovalId(null))
  }, [awaiting, canApprove, caseData.caseId])

  async function saved<T>(task: () => Promise<T>) {
    const result = await run(task)
    if (result) {
      await load()
      onChanged()
    }
    return result
  }

  const createDraft = () =>
    saved(async () => {
      const path = `/v1/cases/${caseData.caseId}`
      const ex = await api.get<{ items: CaseException[] }>(`${path}/exceptions`)
      return api.post<Draft>(`${path}/drafts`, {
        // A resolved exception is not chased again (the backend refuses it too).
        exceptionIds: ex.items.filter((e) => e.status !== 'resolved').map((e) => e.exceptionId),
        ...(contactId ? { proposedContactId: contactId } : {}),
      })
    })

  const saveDraft = (current: Draft) =>
    saved(() =>
      api.put<Draft>(`/v1/drafts/${current.draftId}`, {
        subject,
        body,
        draftVersion: current.draftVersion,
        ...(current.proposedContactId ? { proposedContactId: current.proposedContactId } : {}),
      }),
    )

  async function requestApproval(current: Draft) {
    const approval = await run(() =>
      api.post<Approval>(`/v1/drafts/${current.draftId}/approval-requests`),
    )
    if (approval) {
      setApprovalId(approval.approvalId)
      onChanged()
    }
  }

  return (
    <section aria-labelledby="approval-heading" data-testid="approval-panel">
      <Typography id="approval-heading" variant="h6" component="h2" sx={readOnlyByScreenReader}>
        Message and approval
      </Typography>
      <Columns
        side={<MessageRules />}
        main={
          <>
            {caseData.state === 'sent' && (
              <Alert severity="success" role="status" data-testid="approval-sent">
                The message was approved and sent.
              </Alert>
            )}
            {!draft && actions.includes('create-draft') && (
              <div>
                <Field
                  select
                  label="Proposed recipient"
                  testId="draft-contact"
                  value={contactId}
                  onChange={(e) => setContactId(e.target.value)}
                >
                  <option value="">No recipient yet</option>
                  {contacts.map((c) => (
                    <option key={c.contactId} value={c.contactId}>
                      {c.name} ({c.email})
                    </option>
                  ))}
                </Field>
                <Button
                  variant="contained"
                  data-testid="create-draft-button"
                  sx={{ mt: 3 }}
                  disabled={busy}
                  onClick={() => void createDraft()}
                >
                  Draft message from the checks
                </Button>
              </div>
            )}
            {draft && (
              <div data-testid="draft">
                <Field
                  label="Subject"
                  testId="draft-subject"
                  value={subject}
                  disabled={awaiting || busy}
                  onChange={(e) => setSubject(e.target.value)}
                />
                <Field
                  label="Message"
                  testId="draft-body"
                  multiline
                  minRows={12}
                  value={body}
                  disabled={awaiting || busy}
                  onChange={(e) => setBody(e.target.value)}
                />
                {!awaiting && caseData.state !== 'sent' && (
                  <Stack direction="row" spacing={1}>
                    <Button
                      variant="outlined"
                      data-testid="save-draft-button"
                      disabled={busy || (subject === draft.subject && body === draft.body)}
                      onClick={() => void saveDraft(draft)}
                    >
                      Save changes
                    </Button>
                    {actions.includes('request-approval') && (
                      <Button
                        variant="contained"
                        data-testid="request-approval-button"
                        disabled={busy}
                        onClick={() => void requestApproval(draft)}
                      >
                        Request approval
                      </Button>
                    )}
                  </Stack>
                )}
              </div>
            )}
            {awaiting && !canApprove && (
              <Alert severity="info" role="status" data-testid="waiting-for-owner">
                Waiting for the workspace Owner to review and approve this message.
              </Alert>
            )}
            {awaiting && canApprove && approvalId && !open && (
              <Button
                variant="contained"
                data-testid="open-approval-button"
                onClick={() => setOpen(true)}
              >
                Review and approve
              </Button>
            )}
            {awaiting && canApprove && approvalId && open && (
              <ApproveDialog
                approvalId={approvalId}
                onDone={() => {
                  setOpen(false)
                  onChanged()
                }}
              />
            )}
            <ErrorLine message={error} />
          </>
        }
      />
    </section>
  )
}
