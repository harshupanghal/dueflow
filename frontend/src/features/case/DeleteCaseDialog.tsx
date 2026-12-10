import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogContentText from '@mui/material/DialogContentText'
import DialogTitle from '@mui/material/DialogTitle'
import { useState } from 'react'
import { api } from '../../api/client'
import type { CaseSummary } from '../../api/types'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'

interface Props {
  caseData: CaseSummary
  onDeleted: () => void
  onClose: () => void
}

/** Deleting cannot be undone, so the person types the case number first. */
export function DeleteCaseDialog({ caseData, onDeleted, onClose }: Props) {
  const [typed, setTyped] = useState('')
  const { busy, error, run } = useAction()

  async function remove() {
    const done = await run(async () => {
      await api.del(`/v1/cases/${caseData.caseId}`, { confirmCaseNumber: typed.trim() })
      return true
    })
    if (done) onDeleted()
  }

  return (
    <Dialog open onClose={busy ? undefined : onClose} aria-labelledby="delete-title">
      <DialogTitle id="delete-title">Delete case {caseData.caseNumber}</DialogTitle>
      <DialogContent>
        <DialogContentText>
          This removes the case, its documents and its messages. It cannot be undone.
        </DialogContentText>
        <Field
          label={`Type ${caseData.caseNumber} to confirm`}
          testId="delete-confirm-number"
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
        />
        <ErrorLine message={error} />
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>
          Cancel
        </Button>
        <Button
          color="error"
          variant="contained"
          data-testid="delete-confirm"
          disabled={busy || typed.trim() !== caseData.caseNumber}
          onClick={() => void remove()}
        >
          Delete for ever
        </Button>
      </DialogActions>
    </Dialog>
  )
}
