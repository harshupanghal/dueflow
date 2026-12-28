import Alert from '@mui/material/Alert'
import TextField from '@mui/material/TextField'
import type { TextFieldProps } from '@mui/material/TextField'
import { useState } from 'react'
import { DriveButton } from './DriveButton'
import { driveIsSetUp } from './googleDrive'

type Props = TextFieldProps & { label: string; testId: string }

/** A labelled input; `testId` lands on the control itself. A file can also come from Google Drive,
 *  where the server is set up for it. */
export function Field(props: Props) {
  return props.type === 'file' && driveIsSetUp() ? <DriveField {...props} /> : <Plain {...props} />
}

function Plain({ testId, id, children, slotProps, ...rest }: Props) {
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
        ...slotProps,
      }}
      {...rest}
    >
      {children}
    </TextField>
  )
}

function DriveField(props: Props) {
  const [problem, setProblem] = useState<string | null>(null)
  const button = <DriveButton disabled={props.disabled} onProblem={setProblem} />
  return (
    <Plain
      {...props}
      error={props.error || problem !== null}
      helperText={problem ?? props.helperText}
      slotProps={{ ...props.slotProps, input: { endAdornment: button } }}
    />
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
