import Alert from '@mui/material/Alert'
import TextField from '@mui/material/TextField'
import type { TextFieldProps } from '@mui/material/TextField'

type Props = TextFieldProps & { label: string; testId: string }

/** A labelled input; `testId` lands on the control itself. */
export function Field({ testId, id, children, ...rest }: Props) {
  return (
    <TextField
      id={id ?? testId}
      size="small"
      fullWidth
      margin="dense"
      slotProps={{
        htmlInput: { 'data-testid': testId },
        ...(rest.select ? { select: { native: true }, inputLabel: { shrink: true } } : {}),
        ...(rest.type === 'file' || rest.type === 'date' ? { inputLabel: { shrink: true } } : {}),
      }}
      {...rest}
    >
      {children}
    </TextField>
  )
}

export function ErrorLine({ message }: { message: string | null }) {
  if (!message) return null
  return (
    <Alert severity="error" role="alert" data-testid="error-message">
      {message}
    </Alert>
  )
}
