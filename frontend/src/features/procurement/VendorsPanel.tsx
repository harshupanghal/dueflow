import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { EmptyState } from '../../components/EmptyState'
import { TIMING_LABELS, TIMINGS } from './timings'
import type { VendorList } from './types'

/** Every supplier with its orders counted by how delivery went. */
export function VendorsPanel() {
  const { state, data, error, reload } = useResource(
    () => api.get<VendorList>('/v1/procurement/vendors'),
    [],
  )
  return (
    <DataRegion
      state={state}
      error={error}
      onRetry={reload}
      emptyPrompt={
        <EmptyState
          icon="procurement"
          title="No suppliers yet."
          hint="A supplier appears here with the first quotation you add."
          testId="vendors-empty"
        />
      }
    >
      <TableContainer>
        <Table size="small" aria-label="Suppliers">
          <TableHead>
            <TableRow>
              <TableCell>Supplier</TableCell>
              <TableCell align="right">Quotations</TableCell>
              <TableCell align="right">Orders</TableCell>
              {TIMINGS.map((t) => (
                <TableCell key={t} align="right">
                  {TIMING_LABELS[t]}
                </TableCell>
              ))}
            </TableRow>
          </TableHead>
          <TableBody>
            {data?.items.map((v) => (
              <TableRow key={v.vendorId} hover data-testid="vendor-row">
                <TableCell>
                  <Link to={`/procurement/vendors/${v.vendorId}`}>{v.name}</Link>
                </TableCell>
                <TableCell align="right">{v.quotationCount}</TableCell>
                <TableCell align="right">{v.orderCount}</TableCell>
                {TIMINGS.map((t) => (
                  <TableCell key={t} align="right">
                    {v.deliveries[t]}
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </DataRegion>
  )
}
