import Box from '@mui/material/Box'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import Typography from '@mui/material/Typography'
import type { Buyer } from '../../api/types'
import { count } from '../../components/count'
import { Field } from '../../components/Field'
import { canAdd } from './useOrderDrafts'
import type { Choice } from './useOrderDrafts'

interface Props {
  choice: Choice
  buyers: Buyer[]
  busy: boolean
  onChange: (over: Partial<Choice>) => void
}

const SHOWN = 6

function outcome({ order, result }: Choice): string | null {
  if (result === 'added') return 'Added.'
  return result ?? order.problem ?? (order.alreadyAdded ? 'Already added.' : null)
}

/** One sales order that was read: who, when and what, and whether it can be added. */
export function OrderDraftRow({ choice, buyers, busy, onChange }: Props) {
  const { order } = choice
  const open = canAdd(choice)
  const said = outcome(choice)
  const items = order.lines.slice(0, SHOWN).map((x) => `${x.item}: ${x.quantity} ${x.unit}`.trim())
  const more = order.lines.length - SHOWN
  return (
    <Box
      component="li"
      data-testid="tally-order"
      sx={{ py: 3, borderTop: 1, borderColor: 'divider' }}
    >
      <FormControlLabel
        control={
          <Checkbox
            checked={choice.chosen}
            disabled={!open || busy}
            onChange={(e) => onChange({ chosen: e.target.checked })}
          />
        }
        label={`${order.reference || 'No order number'}, ${order.party || 'no party'}`}
        slotProps={{ typography: { sx: { fontWeight: 500, overflowWrap: 'anywhere' } } }}
      />
      <Box sx={{ pl: 8 }}>
        <Typography variant="body2" color="textSecondary">
          Ordered {order.orderedOn ?? 'on an unknown date'}, promised by{' '}
          {order.dueOn ?? 'no single date'}. {count(order.lines.length, 'item')}
          {items.length > 0 && `: ${items.join(', ')}`}
          {more > 0 && ` and ${more} more`}.
        </Typography>
        {said && (
          <Typography
            variant="body2"
            sx={{ mt: 1, color: choice.result === 'added' ? 'success.main' : 'warning.main' }}
          >
            {said}
          </Typography>
        )}
        {open && !order.buyerId && (
          <Field
            select
            label={`Buyer for ${order.reference}`}
            id={`tally-buyer-${order.reference}-${order.party}`}
            testId="tally-buyer"
            value={choice.buyerId}
            disabled={busy}
            onChange={(e) => onChange({ buyerId: e.target.value })}
          >
            <option value="">Add {order.party} as a new buyer</option>
            {buyers.map((b) => (
              <option key={b.buyerId} value={b.buyerId}>
                {b.name}
              </option>
            ))}
          </Field>
        )}
      </Box>
    </Box>
  )
}
