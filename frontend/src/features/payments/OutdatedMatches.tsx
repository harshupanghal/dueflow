import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import { count as counted } from '../../components/count'

interface Props {
  count: number
  busy: boolean
  onRecheck: () => void
}

/** Invoices changed after the statement was read: says so, and compares again when asked. */
export function OutdatedMatches({ count, busy, onRecheck }: Props) {
  return (
    <Alert
      severity="info"
      data-testid="matches-outdated"
      sx={{ mb: 6 }}
      action={
        <Button
          size="small"
          color="inherit"
          disabled={busy}
          onClick={onRecheck}
          sx={{ whiteSpace: 'nowrap' }}
        >
          Match again
        </Button>
      }
    >
      Cases or invoices changed after this statement was read. {counted(count, 'receipt')} would be
      matched differently now. Cases you chose yourself stay.
    </Alert>
  )
}
