import Box from '@mui/material/Box'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { Panel } from '../../components/Panel'
import type { Margins, Patterns, PriceMove } from './types'
import { LEFT_OUT } from './words'

/** Bought prices that moved, and bought material against what an order was invoiced for. */
export function MarginPanel({ patterns }: { patterns: Patterns }) {
  return (
    <Panel>
      <section aria-labelledby="margin-title">
        <Typography id="margin-title" variant="h6" component="h2" sx={{ mb: 4 }}>
          Costs and margin
        </Typography>
        <Prices moves={patterns.prices} />
        <OrderMargins margins={patterns.margins} />
      </section>
    </Panel>
  )
}

function Prices({ moves }: { moves: PriceMove[] }) {
  return (
    <>
      <Typography variant="subtitle1" component="h3" sx={{ mb: 2 }}>
        Purchase prices that moved
      </Typography>
      {moves.length === 0 ? (
        <Typography variant="body2" data-testid="prices-none">
          No item was ordered twice at different prices in the same unit.
        </Typography>
      ) : (
        <TableContainer>
          <Table size="small" aria-label="Purchase prices that moved">
            <TableHead>
              <TableRow>
                <TableCell>Item</TableCell>
                <TableCell>Last order</TableCell>
                <TableCell>Order before</TableCell>
                <TableCell align="right">Effect on the last order</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {moves.map((m) => (
                <TableRow
                  key={`${m.item} ${m.unit ?? ''}`}
                  data-testid="price-move"
                  sx={{ verticalAlign: 'top' }}
                >
                  <TableCell sx={{ minWidth: 110 }}>
                    {m.item}
                    <Typography variant="body2" color="text.secondary">
                      {m.changePercent.startsWith('-')
                        ? `${m.changePercent.slice(1)}% cheaper`
                        : `${m.changePercent}% dearer`}
                    </Typography>
                  </TableCell>
                  <PriceCell order={m.last} unit={m.unit} />
                  <PriceCell order={m.before} unit={m.unit} />
                  <TableCell align="right">
                    {m.extraCost.startsWith('-')
                      ? `${m.extraCost.slice(1)} less`
                      : `${m.extraCost} more`}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
    </>
  )
}

function PriceCell({ order, unit }: { order: PriceMove['last']; unit: string | null }) {
  return (
    <TableCell sx={{ minWidth: 150 }}>
      {order.unitPrice}
      {unit && ` per ${unit}`}
      <Typography variant="body2" color="text.secondary">
        <Link to={`/procurement/${order.purchaseId}`}>{order.reference}</Link>, {order.vendorName},{' '}
        {order.orderedOn}
      </Typography>
    </TableCell>
  )
}

function OrderMargins({ margins }: { margins: Margins }) {
  return (
    <>
      <Typography variant="subtitle1" component="h3" sx={{ mt: 6, mb: 2 }}>
        Bought material against the invoice
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3, maxWidth: '75ch' }}>
        Quantities from the order’s material list at the last purchase-order price, against the
        invoices’ value before tax. Labour, overhead, freight and waste are not in DueFlow, so what
        is left is not profit.
      </Typography>
      {margins.orders.length === 0 ? (
        <Typography variant="body2" data-testid="margins-none">
          No order has everything this needs yet.
        </Typography>
      ) : (
        <TableContainer>
          <Table size="small" aria-label="Bought material against the invoice">
            <TableHead>
              <TableRow>
                <TableCell>Order</TableCell>
                <TableCell align="right">Material</TableCell>
                <TableCell align="right">Invoiced</TableCell>
                <TableCell align="right">Left</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {margins.orders.map((m) => (
                <TableRow
                  key={m.salesOrderId}
                  data-testid="order-margin"
                  sx={{ verticalAlign: 'top' }}
                >
                  <TableCell>
                    <OrderName order={m} />
                  </TableCell>
                  <TableCell align="right">
                    {m.material}
                    <Typography variant="body2" color="text.secondary">
                      {m.materialShare !== null && `${m.materialShare}%`}
                    </Typography>
                  </TableCell>
                  <TableCell align="right">{m.invoiced}</TableCell>
                  <TableCell align="right">{m.left}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
      {margins.leftOut.map((group) => (
        <Typography key={group.reason} variant="body2" data-testid="margin-left-out" sx={{ mt: 2 }}>
          {LEFT_OUT[group.reason]}:{' '}
          {group.orders.map((o, i) => (
            <Box component="span" key={o.salesOrderId}>
              {i > 0 && '; '}
              <OrderName order={o} />
            </Box>
          ))}
        </Typography>
      ))}
    </>
  )
}

function OrderName({ order }: { order: Margins['leftOut'][number]['orders'][number] }) {
  return (
    <>
      <Link to={`/orders/${order.salesOrderId}`}>{order.reference}</Link>, {order.buyerName}
    </>
  )
}
