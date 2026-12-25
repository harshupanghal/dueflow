import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { Field } from '../../components/Field'
import { LineFileForm } from '../../components/LineFileForm'
import { OrderCheck } from './OrderCheck'
import { PRICED_LINES_HINT } from './types'
import type { Order, Purchase } from './types'
import { SectionHeader } from '../../components/SectionHeader'
import { SidePanel } from '../../components/SidePanel'

interface Props {
  purchase: Purchase
  onChanged: (purchase: Purchase) => void
}

export function OrdersSection({ purchase, onChanged }: Props) {
  const [adding, setAdding] = useState(false)
  const [removing, setRemoving] = useState<Order | null>(null)
  const quotationOf = (order: Order) =>
    purchase.quotations.find((q) => q.quotationId === order.quotationId)
  return (
    <section aria-labelledby="orders-title">
      <SectionHeader
        id="orders-title"
        title="Purchase orders"
        action={
          <Button variant="outlined" data-testid="order-add" onClick={() => setAdding(true)}>
            Check a purchase order
          </Button>
        }
      />
      <SidePanel open={adding} title="Check a purchase order" onClose={() => setAdding(false)}>
        <OrderForm
          purchase={purchase}
          onCancel={() => setAdding(false)}
          onSaved={(changed) => {
            setAdding(false)
            onChanged(changed)
          }}
        />
      </SidePanel>
      {purchase.orders.length === 0 && (
        <Typography color="textSecondary" data-testid="orders-empty">
          Add the order you placed to see where it differs from the supplier's quotation.
        </Typography>
      )}
      <Stack spacing={5}>
        {purchase.orders.map((order) => (
          <OrderCheck
            key={order.orderId}
            order={order}
            quotation={quotationOf(order)}
            onRemove={() => setRemoving(order)}
            onChanged={onChanged}
          />
        ))}
      </Stack>
      <ConfirmDialog
        open={removing !== null}
        title="Remove this purchase order?"
        effect={`${removing?.reference ?? ''} will no longer be checked here. The order itself is not cancelled with the supplier.`}
        confirmLabel="Remove order"
        onConfirm={async () => {
          if (!removing) return
          onChanged(await api.del<Purchase>(`/v1/procurement/orders/${removing.orderId}`))
        }}
        onClose={() => setRemoving(null)}
      />
    </section>
  )
}

interface FormProps {
  purchase: Purchase
  onSaved: (purchase: Purchase) => void
  onCancel: () => void
}

function OrderForm({ purchase, onSaved, onCancel }: FormProps) {
  const [quotationId, setQuotationId] = useState(purchase.quotations[0]?.quotationId ?? '')
  return (
    <LineFileForm
      label="Check a purchase order"
      path={`/v1/procurement/quotations/${quotationId}/orders`}
      testId="order"
      fileLabel="Purchase order lines (CSV)"
      fileHint={PRICED_LINES_HINT}
      saveLabel="Check order"
      onSaved={onSaved}
      onCancel={onCancel}
    >
      <Field
        select
        label="Placed on the quotation from"
        testId="order-quotation"
        value={quotationId}
        onChange={(e) => setQuotationId(e.target.value)}
      >
        {purchase.quotations.map((q) => (
          <option key={q.quotationId} value={q.quotationId}>
            {q.vendorName}, {q.reference}
          </option>
        ))}
      </Field>
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
        <Field label="Order number" name="reference" testId="order-reference" required />
        <Field label="Order date" name="orderedOn" type="date" testId="order-date" required />
      </Stack>
    </LineFileForm>
  )
}
