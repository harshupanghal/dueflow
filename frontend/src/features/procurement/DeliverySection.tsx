import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { DeliveryChip } from '../../components/DeliveryChip'
import { QuietButton } from '../../components/QuietButton'
import { ReceiptForm } from './ReceiptForm'
import type { Delivery, Order, Purchase } from './types'

interface Props {
  order: Order
  onChanged: (purchase: Purchase) => void
}

type Receipt = Delivery['receipts'][number]

/** What arrived against one order, what is still to come, and whether that is late. */
export function DeliverySection({ order, onChanged }: Props) {
  const { delivery } = order
  const [adding, setAdding] = useState(false)
  const [removing, setRemoving] = useState<Receipt | null>(null)
  return (
    <section aria-label={`Delivery of ${order.reference}`} data-testid="order-delivery">
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center', flexWrap: 'wrap', mt: 3 }}>
        <Typography variant="subtitle2" component="h4">
          Delivery
        </Typography>
        <DeliveryChip delivery={delivery} />
        {!adding && (
          <Button size="small" data-testid="receipt-add" onClick={() => setAdding(true)}>
            Record a delivery
          </Button>
        )}
      </Stack>
      <Typography variant="body2" color="textSecondary">
        {delivery.expectedOn
          ? `Expected by ${delivery.expectedOn}, from the delivery time quoted.`
          : 'The quotation does not state a delivery time, so nothing is called late.'}
      </Typography>
      {delivery.status === 'part-received' && (
        <Typography variant="body2" data-testid="delivery-outstanding">
          Still to come: {stillToCome(delivery)}
        </Typography>
      )}
      {delivery.receipts.map((receipt) => (
        <Stack
          key={receipt.receiptId}
          direction="row"
          spacing={2}
          sx={{ alignItems: 'center' }}
          data-testid="receipt"
        >
          <Typography variant="body2">
            {receipt.receivedOn}
            {receipt.reference && ` (${receipt.reference})`}:{' '}
            {receipt.lines.map((line) => `${line.item} ${line.quantity}`).join(', ')}
          </Typography>
          <QuietButton
            aria-label={`Remove the delivery of ${receipt.receivedOn}`}
            onClick={() => setRemoving(receipt)}
          >
            Remove
          </QuietButton>
        </Stack>
      ))}
      {adding && (
        <ReceiptForm
          order={order}
          onCancel={() => setAdding(false)}
          onSaved={(changed) => {
            setAdding(false)
            onChanged(changed)
          }}
        />
      )}
      <ConfirmDialog
        open={removing !== null}
        title="Remove this delivery?"
        effect={`What arrived on ${removing?.receivedOn ?? ''} will no longer count towards the order.`}
        confirmLabel="Remove delivery"
        onConfirm={async () => {
          if (!removing) return
          onChanged(await api.del<Purchase>(`/v1/procurement/receipts/${removing.receiptId}`))
        }}
        onClose={() => setRemoving(null)}
      />
    </section>
  )
}

function stillToCome(delivery: Delivery): string {
  return delivery.items
    .filter((i) => i.outstanding !== '0' && !i.outstanding.startsWith('-'))
    .map((i) => `${i.item} ${i.outstanding}${i.unit ? ` ${i.unit}` : ''}`)
    .join(', ')
}
