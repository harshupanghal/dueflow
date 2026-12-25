import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { QuantitiesForm } from '../../components/QuantitiesForm'
import { DispatchRow } from './DispatchRow'
import { LinesTable } from './LinesTable'
import type { Dispatch, SalesOrder, SectionProps } from './types'
import { SectionHeader } from '../../components/SectionHeader'
import { SidePanel } from '../../components/SidePanel'

/** The items of the order, and every dispatch recorded against them with its proof of delivery. */
export function DispatchesSection({ order, onChanged }: SectionProps) {
  const [adding, setAdding] = useState(false)
  const [removing, setRemoving] = useState<Dispatch | null>(null)
  const path = `/v1/orders/${order.salesOrderId}/dispatches`
  return (
    <section aria-labelledby="dispatches-title">
      <SectionHeader
        id="dispatches-title"
        underTab
        hint="What was ordered, sent and recorded as delivered."
        title="Items and dispatches"
        action={
          <Button variant="outlined" data-testid="dispatch-add" onClick={() => setAdding(true)}>
            Record a dispatch
          </Button>
        }
      />
      <SidePanel open={adding} title="Record a dispatch" onClose={() => setAdding(false)}>
        <QuantitiesForm
          label="Record a dispatch"
          testId="dispatch"
          dayLabel="Dispatched on"
          referenceLabel="Challan or e-way bill no. (optional)"
          verb="sent"
          saveLabel="Save dispatch"
          items={order.lines.map((l) => ({
            item: l.item,
            unit: l.unit,
            hint: `Ordered ${l.ordered}, sent so far ${l.dispatched}`,
          }))}
          save={({ day, reference, lines }) =>
            api.post<SalesOrder>(path, { dispatchedOn: day, reference, lines })
          }
          onSaved={(changed) => {
            setAdding(false)
            onChanged(changed)
          }}
          onCancel={() => setAdding(false)}
        />
      </SidePanel>
      <LinesTable lines={order.lines} fileName={order.fileName} />
      <Typography variant="subtitle1" component="h3" sx={{ mt: 10, mb: 2 }}>
        Dispatches
      </Typography>
      <Box component="ul" sx={{ m: 0, p: 0, listStyle: 'none' }}>
        {order.dispatches.length === 0 && (
          <Typography component="li" color="textSecondary">
            Nothing dispatched yet.
          </Typography>
        )}
        {order.dispatches.map((d) => (
          <DispatchRow
            key={d.dispatchId}
            dispatch={d}
            path={path}
            onChanged={onChanged}
            onRemove={() => setRemoving(d)}
          />
        ))}
      </Box>
      <ConfirmDialog
        open={removing !== null}
        title="Remove this dispatch?"
        effect={`What was sent on ${removing?.dispatchedOn ?? ''} will no longer count towards the order.`}
        confirmLabel="Remove dispatch"
        onConfirm={async () => {
          if (removing) onChanged(await api.del<SalesOrder>(`${path}/${removing.dispatchId}`))
        }}
        onClose={() => setRemoving(null)}
      />
    </section>
  )
}
