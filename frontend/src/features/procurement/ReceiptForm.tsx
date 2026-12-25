import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import type { Order, Purchase } from './types'

interface Props {
  order: Order
  onSaved: (purchase: Purchase) => void
  onCancel: () => void
}

/** What arrived in one delivery. The person types each quantity; an item left blank did not
 *  arrive. The figures shown under a field are what is still to come, never filled in for them. */
export function ReceiptForm({ order, onSaved, onCancel }: Props) {
  const { busy, error, run } = useAction()
  const [receivedOn, setReceivedOn] = useState('')
  const [reference, setReference] = useState('')
  const [quantities, setQuantities] = useState<Record<string, string>>({})
  const lines = Object.entries(quantities)
    .filter(([, quantity]) => quantity.trim())
    .map(([item, quantity]) => ({ item, quantity }))

  async function save(e: FormEvent) {
    e.preventDefault()
    const body = { receivedOn, reference: reference.trim() || null, lines }
    const purchase = await run(() =>
      api.post<Purchase>(`/v1/procurement/orders/${order.orderId}/receipts`, body),
    )
    if (purchase) onSaved(purchase)
  }

  return (
    <form aria-label="Record a delivery" data-testid="receipt-form" onSubmit={(e) => void save(e)}>
      <Stack spacing={2} sx={{ maxWidth: 640, mt: 2 }}>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
          <Field
            label="Received on"
            type="date"
            testId="receipt-date"
            required
            value={receivedOn}
            onChange={(e) => setReceivedOn(e.target.value)}
          />
          <Field
            label="Challan or GRN number (optional)"
            testId="receipt-reference"
            value={reference}
            onChange={(e) => setReference(e.target.value)}
          />
        </Stack>
        {order.delivery.items.map((item) => (
          <Field
            key={item.item}
            id={`receipt-${order.orderId}-${item.item}`}
            label={`${item.item}: quantity received${item.unit ? ` (${item.unit})` : ''}`}
            testId={`receipt-quantity-${item.item}`}
            helperText={`Ordered ${item.ordered}, received so far ${item.received}`}
            value={quantities[item.item] ?? ''}
            onChange={(e) => setQuantities({ ...quantities, [item.item]: e.target.value })}
          />
        ))}
        <ErrorLine message={error} />
        <Stack direction="row" spacing={2}>
          <Button
            type="submit"
            variant="contained"
            size="small"
            disabled={busy || !receivedOn || lines.length === 0}
            data-testid="receipt-save"
          >
            {busy ? 'Saving…' : 'Save delivery'}
          </Button>
          <Button size="small" disabled={busy} onClick={onCancel}>
            Cancel
          </Button>
        </Stack>
      </Stack>
    </form>
  )
}
