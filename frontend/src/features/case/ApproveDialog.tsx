import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useEffect, useState } from 'react'
import { api } from '../../api/client'
import type { ApprovalPreview } from '../../api/types'
import { useAction } from '../../api/useAction'
import { DocumentLink } from '../../components/DocumentLink'
import { ErrorLine, Field } from '../../components/Field'
import { Icon } from '../../components/Icon'
import { fileSize } from './labels'

const BLOCK_TEXT: Record<string, string> = {
  checks_stale: 'The checks are out of date. Run them again before approving.',
  cited_value_unconfirmed: 'A value cited in this message is not confirmed.',
  content_changed: 'The case changed after this approval was requested.',
}

interface Props {
  approvalId: string
  onDone: () => void
}

/** The Owner's last look: the exact message, the recipient and the address check. The
 *  Idempotency-Key is created once, when this opens, so a double click sends once. */
export function ApproveDialog({ approvalId, onDone }: Props) {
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
    const body = {
      selectedContactId: contactId,
      contentHash: preview!.contentHash,
      caseContentVersion: preview!.caseContentVersion,
      addressChecked,
    }
    const result = await run(() =>
      api.post(`/v1/approvals/${approvalId}/approve`, body, {
        'Idempotency-Key': idempotencyKey,
      }),
    )
    if (result) onDone()
  }

  async function reject() {
    const result = await run(() => api.post(`/v1/approvals/${approvalId}/reject`, { reason }))
    if (result) onDone()
  }

  return (
    <Paper role="dialog" aria-label="Approve message" data-testid="approve-dialog" sx={{ p: 2 }}>
      <Typography variant="subtitle1" component="h3">
        Message to send
      </Typography>
      <Typography variant="subtitle2" data-testid="preview-subject">
        {preview.subject}
      </Typography>
      <Typography data-testid="preview-body" sx={{ whiteSpace: 'pre-wrap', my: 1 }}>
        {preview.body}
      </Typography>
      {(preview.attachments ?? []).length > 0 && (
        <Box component="ul" aria-label="Attached files" sx={{ listStyle: 'none', p: 0, my: 4 }}>
          {preview.attachments!.map((file) => (
            <Box component="li" key={file.documentId} sx={{ display: 'flex', gap: 3, py: 1 }}>
              <Icon name="file" sx={{ color: 'text.secondary' }} />
              <Typography variant="body2" sx={{ overflowWrap: 'anywhere' }}>
                {file.name}, {fileSize(file.sizeBytes)}
              </Typography>
              <DocumentLink documentId={file.documentId} label={`Download ${file.name}`} />
            </Box>
          ))}
        </Box>
      )}
      <Field
        select
        label="Send to"
        testId="approve-recipient"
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
      </Field>
      {recipient && (
        <Typography data-testid="approve-address">Address: {recipient.email}</Typography>
      )}
      {blocking.map((w) => (
        <Alert key={w.code} severity="error" data-testid={`approve-block-${w.code}`}>
          {BLOCK_TEXT[w.code] ?? 'This approval is blocked.'}
        </Alert>
      ))}
      {needsCheck && (
        <FormControlLabel
          label="I checked that this address is right. It is new or changed."
          control={
            <Checkbox
              slotProps={{ input: { 'data-testid': 'approve-address-check' } as object }}
              checked={addressChecked}
              onChange={(e) => setAddressChecked(e.target.checked)}
            />
          }
        />
      )}
      <ErrorLine message={error} />
      <Button
        variant="contained"
        data-testid="approve-button"
        disabled={!canApprove}
        onClick={() => void approve()}
      >
        {busy ? 'Sending…' : 'Approve and send'}
      </Button>
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mt: 1 }}>
        <Field
          label="Reason for rejecting"
          testId="reject-reason"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
        <Button
          color="error"
          data-testid="reject-button"
          disabled={busy || reason.trim() === ''}
          onClick={() => void reject()}
        >
          Reject
        </Button>
      </Stack>
    </Paper>
  )
}
