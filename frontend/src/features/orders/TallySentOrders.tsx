import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import { api } from '../../api/client'
import { useTallySent } from '../../api/useTallySent'
import { count } from '../../components/count'
import { day } from '../../components/day'
import type { TallyDraft } from './types'

interface Props {
  busy: boolean
  onRead: (drafts: () => Promise<TallyDraft>) => void
}

/** Offers the orders Tally itself sent; says nothing where it sent none. */
export function TallySentOrders({ busy, onRead }: Props) {
  const orders = useTallySent().data?.orders
  if (!orders) return null
  return (
    <Alert
      severity="info"
      data-testid="tally-sent"
      action={
        <Button
          size="small"
          disabled={busy}
          onClick={() => onRead(() => api.post<TallyDraft>('/v1/connections/tally/orders/drafts'))}
        >
          Show them
        </Button>
      }
    >
      Tally sent {count(orders.rowCount, 'sales order')} on {day(orders.receivedAt)}.
    </Alert>
  )
}
