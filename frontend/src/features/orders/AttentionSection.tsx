import Box from '@mui/material/Box'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { AssigneeControl } from './AssigneeControl'
import { OrderStateChip } from './OrderStateChip'
import type { SectionProps } from './types'
import { reasonText } from '../../components/orderReasons'
import { UNKNOWNS } from './words'

/** Where the order stands: each reason it needs attention, what is not known, and who has it. */
export function AttentionSection({ order, onChanged }: SectionProps) {
  return (
    <section aria-labelledby="attention-title">
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center', mb: 2 }}>
        <Typography id="attention-title" variant="h6" component="h2">
          Where it stands
        </Typography>
        <OrderStateChip state={order.state} />
      </Stack>
      {order.deliveredOn && (
        <Typography>Everything ordered was delivered by {order.deliveredOn}.</Typography>
      )}
      {order.state === 'clear' && (
        <Typography>Nothing recorded so far is late or short.</Typography>
      )}
      {order.reasons.length > 0 && (
        <Box component="ul" sx={{ m: 0, pl: 5 }} data-testid="order-reasons">
          {order.reasons.map((r) => (
            <Typography component="li" key={`${r.kind} ${r.subject ?? ''}`}>
              {reasonText(r)}
            </Typography>
          ))}
        </Box>
      )}
      {order.unknowns
        .filter((u) => UNKNOWNS[u])
        .map((u) => (
          <Typography key={u} variant="body2" color="text.secondary" data-testid="order-unknown">
            {UNKNOWNS[u]}
          </Typography>
        ))}
      <AssigneeControl order={order} onChanged={onChanged} />
      {order.cases.length > 0 && (
        <Typography variant="body2" sx={{ mt: 2 }} data-testid="order-cases">
          Invoice cases with this buyer and order number:{' '}
          {order.cases.map((c, i) => (
            <span key={c.caseId}>
              {i > 0 && ', '}
              <Link to={`/cases/${c.caseId}`}>{c.invoiceNumber ?? c.caseNumber}</Link>
            </span>
          ))}
        </Typography>
      )}
    </section>
  )
}
