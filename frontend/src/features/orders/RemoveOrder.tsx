import Button from '@mui/material/Button'
import { useState } from 'react'
import { api } from '../../api/client'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import type { SalesOrder } from './types'

export function RemoveOrder({ order, onRemoved }: { order: SalesOrder; onRemoved: () => void }) {
  const [asking, setAsking] = useState(false)
  return (
    <>
      <Button data-testid="order-remove" onClick={() => setAsking(true)}>
        Remove order
      </Button>
      <ConfirmDialog
        open={asking}
        title="Remove this order?"
        effect={`${order.reference} will no longer be followed here. The buyer is not told.`}
        confirmLabel="Remove order"
        onConfirm={async () => {
          await api.del(`/v1/orders/${order.salesOrderId}`)
          onRemoved()
        }}
        onClose={() => setAsking(false)}
      />
    </>
  )
}
