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
import type { PurchaseList } from './types'

export function PurchasesTable() {
  const { state, data, error, reload } = useResource(
    () => api.get<PurchaseList>('/v1/procurement/purchases'),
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
          title="No purchases yet."
          hint="Name what you are buying, then add each supplier's quotation as a CSV file."
          testId="purchases-empty"
        />
      }
    >
      <TableContainer>
        <Table size="small" aria-label="Purchases">
          <TableHead>
            <TableRow>
              <TableCell>Purchase</TableCell>
              <TableCell>Started</TableCell>
              <TableCell align="right">Quotations</TableCell>
              <TableCell align="right">Orders checked</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {data?.items.map((p) => (
              <TableRow key={p.purchaseId} hover data-testid="purchase-row">
                <TableCell>
                  <Link to={`/procurement/${p.purchaseId}`}>{p.title}</Link>
                </TableCell>
                <TableCell>{new Date(p.createdAt).toLocaleDateString()}</TableCell>
                <TableCell align="right">{p.quotationCount}</TableCell>
                <TableCell align="right">{p.orderCount}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </DataRegion>
  )
}
