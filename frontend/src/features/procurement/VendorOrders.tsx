import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { DeliveryChip } from '../../components/DeliveryChip'
import type { VendorDetail } from './types'

export function VendorOrders({ orders }: { orders: VendorDetail['orders'] }) {
  return (
    <section aria-labelledby="vendor-orders-title">
      <Typography id="vendor-orders-title" variant="h6" component="h2" sx={{ mb: 2 }}>
        Orders and deliveries
      </Typography>
      {orders.length === 0 ? (
        <Typography color="text.secondary">No orders placed with this supplier yet.</Typography>
      ) : (
        <TableContainer>
          <Table
            size="small"
            aria-labelledby="vendor-orders-title"
            sx={{ '& td, & th': { whiteSpace: 'nowrap' } }}
          >
            <TableHead>
              <TableRow>
                <TableCell>Order</TableCell>
                <TableCell>Purchase</TableCell>
                <TableCell>Ordered</TableCell>
                <TableCell>Expected</TableCell>
                <TableCell>Completed</TableCell>
                <TableCell>Delivery</TableCell>
                <TableCell align="right">Differences</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {orders.map((o) => (
                <TableRow key={o.orderId} hover data-testid="vendor-order">
                  <TableCell>{o.reference}</TableCell>
                  <TableCell>
                    <Link to={`/procurement/${o.purchaseId}`}>{o.purchaseTitle}</Link>
                  </TableCell>
                  <TableCell>{o.orderedOn}</TableCell>
                  <TableCell>{o.expectedOn ?? 'Not stated'}</TableCell>
                  <TableCell>{o.completedOn ?? '—'}</TableCell>
                  <TableCell>
                    <DeliveryChip delivery={o} />
                  </TableCell>
                  <TableCell align="right">{o.differences}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
    </section>
  )
}
