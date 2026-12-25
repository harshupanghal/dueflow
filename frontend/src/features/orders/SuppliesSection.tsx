import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { useResource } from '../../api/useResource'
import { QuietButton } from '../../components/QuietButton'
import { DeliveryChip } from '../../components/DeliveryChip'
import { ErrorLine, Field } from '../../components/Field'
import { SectionHeader } from '../../components/SectionHeader'
import type { PlacedOrderList, SalesOrder, SectionProps } from './types'

/** The supplier orders this customer order waits for. A person links them; none is guessed. */
export function SuppliesSection({ order, onChanged }: SectionProps) {
  const { data } = useResource(() => api.get<PlacedOrderList>('/v1/procurement/orders'), [])
  const { busy, error, run } = useAction()
  const linked = order.supplies.map((s) => s.orderId)
  const others = data?.items.filter((p) => !linked.includes(p.orderId)) ?? []

  async function link(orderIds: string[]) {
    const changed = await run(() =>
      api.put<SalesOrder>(`/v1/orders/${order.salesOrderId}/supplies`, { orderIds }),
    )
    if (changed) onChanged(changed)
  }

  return (
    <section aria-labelledby="supplies-title">
      <SectionHeader
        id="supplies-title"
        title="Supplier orders it waits for"
        underTab
        hint="Material this order waits for. A person links it; nothing is guessed."
      />
      {order.supplies.length === 0 && <Typography color="textSecondary">None linked.</Typography>}
      {order.supplies.map((s) => (
        <Stack
          key={s.orderId}
          direction="row"
          spacing={2}
          useFlexGap
          sx={{
            alignItems: 'center',
            flexWrap: 'wrap',
            py: 3,
            borderTop: 1,
            borderColor: 'divider',
          }}
          data-testid="supply-row"
        >
          <Typography sx={{ flexGrow: 1 }}>
            <Link to={`/procurement/${s.purchaseId}`}>{s.reference}</Link>, {s.vendorName},{' '}
            {s.expectedOn ? `expected ${s.expectedOn}` : 'no expected date'}
          </Typography>
          <DeliveryChip delivery={s} />
          <QuietButton
            disabled={busy}
            aria-label={`Unlink ${s.reference}`}
            onClick={() => void link(linked.filter((id) => id !== s.orderId))}
          >
            Unlink
          </QuietButton>
        </Stack>
      ))}
      {others.length > 0 && (
        <Field
          select
          label="Link a supplier order"
          testId="supply-choice"
          sx={{ maxWidth: 420, mt: 6 }}
          disabled={busy}
          value=""
          onChange={(e) => void link([...linked, e.target.value])}
        >
          <option value="">Choose a supplier order</option>
          {others.map((p) => (
            <option key={p.orderId} value={p.orderId}>
              {p.reference}, {p.vendorName}
            </option>
          ))}
        </Field>
      )}
      <ErrorLine message={error} />
    </section>
  )
}
