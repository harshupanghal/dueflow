import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { reasonText } from '../../components/orderReasons'
import { StatusIcon } from '../../components/StatusChip'
import { AssigneeControl } from './AssigneeControl'
import type { SectionProps } from './types'
import { UNKNOWNS } from './words'

/** Where the order stands: each reason it needs attention and what is not known on the left, the
 *  facts everyone asks for on the right. */
export function AttentionSection({ order, onChanged }: SectionProps) {
  const sent = order.lines.filter((l) => Number(l.outstanding) <= 0).length
  return (
    <Box
      component="section"
      aria-labelledby="attention-title"
      sx={{
        display: 'grid',
        gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'minmax(0, 1fr) 340px' },
        columnGap: 16,
        rowGap: 8,
      }}
    >
      <div>
        <Typography id="attention-title" variant="h6" component="h2" sx={{ mb: 3 }}>
          Where it stands
        </Typography>
        {order.deliveredOn && (
          <Line kind="success">Everything ordered was delivered by {order.deliveredOn}.</Line>
        )}
        {order.state === 'clear' && (
          <Line kind="success">Nothing recorded so far is late or short.</Line>
        )}
        {order.reasons.length > 0 && (
          <Box component="ul" sx={{ m: 0, p: 0, listStyle: 'none' }} data-testid="order-reasons">
            {order.reasons.map((r) => (
              <Line key={`${r.kind} ${r.subject ?? ''}`} kind="danger" item>
                {reasonText(r)}
              </Line>
            ))}
          </Box>
        )}
        {order.unknowns
          .filter((u) => UNKNOWNS[u])
          .map((u) => (
            <Line key={u} kind="neutral" testId="order-unknown">
              {UNKNOWNS[u]}
            </Line>
          ))}
        {order.reasons.some((r) => r.kind === 'material-short') && (
          <Typography variant="body2" color="textSecondary" sx={{ mt: 2 }}>
            What is short is counted after stock and linked supplier orders.
          </Typography>
        )}
      </div>
      <Box component="dl" sx={{ m: 0, display: 'grid', gap: 4, alignContent: 'start' }}>
        <Fact name="Promised by">{order.dueOn ?? 'Not recorded'}</Fact>
        <Fact name="Sent in full">
          {sent} of {order.lines.length} items
        </Fact>
        <Fact name="Responsible">
          <AssigneeControl order={order} onChanged={onChanged} />
        </Fact>
        {order.cases.length > 0 && (
          <Fact name="Invoice cases for this order number">
            <span data-testid="order-cases">
              {order.cases.map((c, i) => (
                <span key={c.caseId}>
                  {i > 0 && ', '}
                  <Link to={`/cases/${c.caseId}`}>{c.invoiceNumber ?? c.caseNumber}</Link>
                </span>
              ))}
            </span>
          </Fact>
        )}
      </Box>
    </Box>
  )
}

interface LineProps {
  kind: 'success' | 'danger' | 'neutral'
  item?: boolean
  testId?: string
  children: ReactNode
}

function Line({ kind, item, testId, children }: LineProps) {
  return (
    <Typography
      component={item ? 'li' : 'div'}
      data-testid={testId}
      color={kind === 'neutral' ? 'textSecondary' : undefined}
      sx={{ display: 'flex', gap: 2.5, py: 1.5, maxWidth: '75ch', '& svg': { mt: 0.5 } }}
    >
      <StatusIcon kind={kind} label="" />
      <span>{children}</span>
    </Typography>
  )
}

function Fact({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div>
      <Box component="dt" sx={{ fontSize: '0.8125rem', color: 'text.secondary' }}>
        {name}
      </Box>
      <Box component="dd" sx={{ m: 0, fontWeight: 500 }}>
        {children}
      </Box>
    </div>
  )
}
