import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import type { CaseSummary } from '../../api/types'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { DeleteCaseDialog } from './DeleteCaseDialog'

// [action, the allowedActions name that offers it, button, what confirming does]
const ACTIONS = [
  [
    'request-acceptance',
    'request-acceptance',
    'Request acceptance',
    'Marks that you are waiting for the Owner to record the buyer accepting this invoice.',
  ],
  ['accept', 'accept', 'Mark accepted', 'Records that the buyer accepted the invoice.'],
  [
    'close',
    'close',
    'Close case',
    'Closes the case. It and its files are deleted 90 days after closing unless reopened.',
  ],
  ['reopen', 'reopen', 'Reopen case', 'Reopens the case. Checks have to be run again.'],
  [
    'resolve-send-delivered',
    'resolve-send',
    'Message was delivered',
    'Use this only after checking with your mail provider that the message arrived.',
  ],
  [
    'resolve-send-not-sent',
    'resolve-send',
    'Message was not sent',
    'Use this only after checking with your mail provider. A new approval is needed to send again.',
  ],
] as const

interface Props {
  caseData: CaseSummary
  onChanged: () => void
  onDeleted: () => void
}

/** What can be done with the case as a whole. The backend decides and checks every action. */
export function LifecyclePanel({ caseData, onChanged, onDeleted }: Props) {
  const [chosen, setChosen] = useState<(typeof ACTIONS)[number] | null>(null)
  const [deleting, setDeleting] = useState(false)
  const offered = ACTIONS.filter(
    ([action, permission]) =>
      caseData.allowedActions.includes(permission) &&
      !(action === 'request-acceptance' && caseData.acceptanceRequested),
  )

  async function perform(action: string) {
    try {
      await api.post(`/v1/cases/${caseData.caseId}/actions/${action}`, {
        caseVersion: caseData.version,
      })
    } finally {
      onChanged() // after a refusal too: the case may have moved on
    }
  }

  return (
    <section aria-label="Case actions" data-testid="lifecycle-panel">
      {caseData.allowedActions.includes('resolve-send') && (
        <Alert severity="warning">
          We do not know whether the message was sent. Check, then record the answer.
        </Alert>
      )}
      {caseData.acceptanceRequested && <Typography>Acceptance has been requested.</Typography>}
      {caseData.deleteOn && (
        <Typography>This case will be deleted on {caseData.deleteOn}.</Typography>
      )}
      <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap', mt: 1 }}>
        {offered.map((entry) => (
          <Button
            key={entry[0]}
            variant="outlined"
            size="small"
            data-testid={`action-${entry[0]}`}
            onClick={() => setChosen(entry)}
          >
            {entry[2]}
          </Button>
        ))}
        {caseData.allowedActions.includes('delete') && (
          <Button
            color="error"
            size="small"
            data-testid="action-delete"
            onClick={() => setDeleting(true)}
          >
            Delete case
          </Button>
        )}
      </Stack>
      {chosen && (
        <ConfirmDialog
          open
          title={chosen[2]}
          effect={chosen[3]}
          confirmLabel={chosen[2]}
          onConfirm={() => perform(chosen[0])}
          onClose={() => setChosen(null)}
        />
      )}
      {deleting && (
        <DeleteCaseDialog
          caseData={caseData}
          onDeleted={onDeleted}
          onClose={() => setDeleting(false)}
        />
      )}
    </section>
  )
}
