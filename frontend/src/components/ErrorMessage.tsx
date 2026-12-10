import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import { errorText } from '../api/client'

interface Props {
  error: unknown
  onRetry?: () => void
}

/** The only place an API error is shown: the plain text from `errorText`, never a body, stack or
 *  details, with Retry when the caller can retry. */
export function ErrorMessage({ error, onRetry }: Props) {
  return (
    <Alert
      severity="error"
      role="alert"
      data-testid="error-message"
      action={
        onRetry && (
          <Button color="inherit" size="small" onClick={onRetry}>
            Retry
          </Button>
        )
      }
    >
      {errorText(error)}
    </Alert>
  )
}
