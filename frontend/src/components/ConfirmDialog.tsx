import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogContentText from '@mui/material/DialogContentText'
import DialogTitle from '@mui/material/DialogTitle'
import { useEffect, useId, useState } from 'react'
import { ErrorMessage } from './ErrorMessage'

interface Props {
  open: boolean
  title: string
  effect: string
  confirmLabel: string
  onConfirm: () => Promise<unknown> | void
  onClose: () => void
}

/** Asks the person to confirm an action and says what it will do. Focus stays inside while open
 *  and returns to the opener on close. While the action runs both buttons are disabled; a failure
 *  keeps the dialog open with the plain error. */
export function ConfirmDialog({ open, title, effect, confirmLabel, onConfirm, onClose }: Props) {
  const id = useId()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)

  useEffect(() => {
    if (open) setError(null)
  }, [open])

  const close = () => {
    if (!busy) onClose()
  }

  const confirm = async () => {
    setBusy(true)
    setError(null)
    try {
      await onConfirm()
      setBusy(false)
      onClose()
    } catch (e) {
      setBusy(false)
      setError(e)
    }
  }

  return (
    <Dialog
      open={open}
      onClose={close}
      aria-labelledby={`${id}-title`}
      aria-describedby={`${id}-effect`}
    >
      <DialogTitle id={`${id}-title`}>{title}</DialogTitle>
      <DialogContent>
        <DialogContentText id={`${id}-effect`}>{effect}</DialogContentText>
        {error !== null && <ErrorMessage error={error} />}
      </DialogContent>
      <DialogActions>
        <Button onClick={close} disabled={busy}>
          Cancel
        </Button>
        <Button variant="contained" onClick={() => void confirm()} disabled={busy}>
          {confirmLabel}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
