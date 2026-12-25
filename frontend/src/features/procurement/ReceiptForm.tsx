import { api } from '../../api/client'
import { QuantitiesForm } from '../../components/QuantitiesForm'
import type { Order, Purchase } from './types'

interface Props {
  order: Order
  onSaved: (purchase: Purchase) => void
  onCancel: () => void
}

/** What arrived from the supplier in one delivery. */
export function ReceiptForm({ order, onSaved, onCancel }: Props) {
  return (
    <QuantitiesForm
      label="Record a delivery"
      testId="receipt"
      dayLabel="Received on"
      referenceLabel="Challan or GRN number (optional)"
      verb="received"
      saveLabel="Save delivery"
      items={order.delivery.items.map((i) => ({
        item: i.item,
        unit: i.unit,
        hint: `Ordered ${i.ordered}, received so far ${i.received}`,
      }))}
      save={({ day, reference, lines }) =>
        api.post<Purchase>(`/v1/procurement/orders/${order.orderId}/receipts`, {
          receivedOn: day,
          reference,
          lines,
        })
      }
      onSaved={onSaved}
      onCancel={onCancel}
    />
  )
}
