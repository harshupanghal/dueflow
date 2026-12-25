import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { StatusChip } from '../../components/StatusChip'
import { ImportSection } from './ImportSection'
import { OrderLink } from './OrderLink'
import type { NeededItem, SignalsProps } from './types'
import { withUnit } from './words'

/** Every item open orders need, short ones first, and the orders left without it. */
export function MaterialsPanel({ signals, onChanged }: SignalsProps) {
  return (
    <ImportSection
      kind="stock"
      title="Material"
      list="stock count"
      dateLabel="Stock counted on"
      fileHint="The first row names the columns: item and quantity. Unit, description and location are read when present."
      imported={signals.stock}
      onChanged={onChanged}
    >
      {signals.materials.length === 0 ? (
        <Typography data-testid="signals-no-materials">
          No open order has a material list. Import one on each order’s page to see what is short.
        </Typography>
      ) : (
        <>
          <Typography variant="body2" sx={{ mb: 2, maxWidth: '75ch' }}>
            Stock and later deliveries go to the order promised first. This is only how DueFlow
            counts: nothing is reserved.
          </Typography>
          <TableContainer>
            <Table size="small" aria-label="Material needed by open orders">
              <TableHead>
                <TableRow>
                  <TableCell>Item</TableCell>
                  <TableCell align="right">Short</TableCell>
                  <TableCell align="right">Needed</TableCell>
                  <TableCell align="right">In hand</TableCell>
                  <TableCell align="right">Coming</TableCell>
                  <TableCell sx={{ minWidth: 260 }}>Orders</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {signals.materials.map((m) => (
                  <ItemRow key={`${m.item} ${m.unit ?? ''}`} item={m} />
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </>
      )}
    </ImportSection>
  )
}

function ItemRow({ item }: { item: NeededItem }) {
  const isShort = item.orders.some((o) => o.status === 'short')
  return (
    <TableRow data-testid="needed-item" sx={{ verticalAlign: 'top' }}>
      <TableCell sx={{ minWidth: 130 }}>
        {item.item}
        {item.unit && ` (${item.unit})`}
        <Typography variant="body2" color="text.secondary">
          {item.description}
        </Typography>
      </TableCell>
      <TableCell align="right">
        {isShort ? <StatusChip kind="danger" label={item.short} /> : item.short}
      </TableCell>
      <TableCell align="right">{item.needed}</TableCell>
      <TableCell align="right" sx={{ minWidth: 120 }}>
        {item.inHand}
        <Typography variant="caption" component="div" color="text.secondary">
          {item.counted === null ? 'not in the stock count' : `${item.counted} counted`}
          {item.setAside && item.setAside !== '0' && `, ${item.setAside} set aside`}
        </Typography>
      </TableCell>
      <TableCell align="right">{item.coming}</TableCell>
      <TableCell>
        {item.orders.map((o) => (
          <Typography key={o.salesOrderId} variant="body2">
            <OrderLink order={o} />, {o.dueOn ? `promised ${o.dueOn}` : 'no promised date'}
            {o.status === 'short' && <strong>: short {withUnit(o.short, item.unit)}</strong>}
            {o.status === 'coming' && `: waiting for ${withUnit(o.coming, item.unit)}`}
          </Typography>
        ))}
        {item.shared && (
          <Typography variant="body2" color="text.secondary">
            Each order counts the stock on its own list, which may be the same stock.
          </Typography>
        )}
        {item.notLinked.map((p) => (
          <Typography key={p.reference} variant="body2" color="text.secondary">
            <Link to={`/procurement/${p.purchaseId}`}>{p.reference}</Link> from {p.vendorName} still
            owes {withUnit(p.quantity, item.unit)} and is not linked to any order.
          </Typography>
        ))}
      </TableCell>
    </TableRow>
  )
}
