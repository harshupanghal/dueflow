import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { money } from '../../components/money'
import { signed } from './signed'
import type { VendorDetail } from './types'

type Item = VendorDetail['items'][number]

/** Every price this supplier quoted, newest first per item. The quantity sits beside the price
 *  because a different quantity often explains a different price. */
export function VendorPrices({ items }: { items: Item[] }) {
  return (
    <section aria-labelledby="vendor-prices-title">
      <Typography id="vendor-prices-title" variant="h6" component="h2" sx={{ mb: 2 }}>
        Quoted prices
      </Typography>
      {items.length === 0 ? (
        <Typography color="textSecondary">No quotations from this supplier now.</Typography>
      ) : (
        <TableContainer>
          <Table size="small" aria-labelledby="vendor-prices-title">
            <TableHead>
              <TableRow>
                <TableCell>Item</TableCell>
                <TableCell>Quoted on</TableCell>
                <TableCell>Quotation</TableCell>
                <TableCell align="right">Quantity</TableCell>
                <TableCell align="right">Unit price</TableCell>
                <TableCell align="right">Change from the one before</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>{items.map(itemRows)}</TableBody>
          </Table>
        </TableContainer>
      )}
    </section>
  )
}

function itemRows({ item, prices }: Item) {
  return prices.map((p, index) => (
    <TableRow key={`${item}-${p.quotationId}`} data-testid="vendor-price">
      {index === 0 && (
        <TableCell
          component="th"
          scope="rowgroup"
          rowSpan={prices.length}
          sx={{ verticalAlign: 'top' }}
        >
          {item}
        </TableCell>
      )}
      <TableCell>{p.quotedOn}</TableCell>
      <TableCell>
        <Link to={`/procurement/${p.purchaseId}`}>{p.reference}</Link>
      </TableCell>
      <TableCell align="right">
        {p.quantity} {p.unit}
      </TableCell>
      <TableCell align="right">{money(p.unitPrice)}</TableCell>
      <TableCell align="right">
        {p.change === null ? '—' : `${signed(p.change)} (${signed(p.changePercent)}%)`}
      </TableCell>
    </TableRow>
  ))
}
