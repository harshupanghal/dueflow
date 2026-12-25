import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { Panel } from '../../components/Panel'
import { TIMING_LABELS, TIMINGS } from './timings'
import type { VendorList } from './types'

/** Every supplier with its orders counted by how delivery went. Nothing to show before the first
 *  quotation, so the panel then stays away. */
export function VendorsPanel() {
  const { state, data, error, reload } = useResource(
    () => api.get<VendorList>('/v1/procurement/vendors'),
    [],
  )
  if (state === 'empty') return null
  return (
    <Panel>
      <Typography id="vendors-title" variant="h6" component="h2" sx={{ mb: 3 }}>
        Suppliers
      </Typography>
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        <TableContainer>
          <Table size="small" aria-labelledby="vendors-title">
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
    </Panel>
  )
}
