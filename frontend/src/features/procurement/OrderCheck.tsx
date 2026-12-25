import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { QuietButton } from '../../components/QuietButton'
import { StatusChip } from '../../components/StatusChip'
import { DeliverySection } from './DeliverySection'
import { signed } from './signed'
import { FINDING_LABELS } from './types'
import type { Order, OrderFinding, Purchase, Quotation } from './types'

interface Props {
  order: Order
  quotation: Quotation | undefined
  onRemove: () => void
  onChanged: (purchase: Purchase) => void
}

/** One order against its quotation: what differs, both values, and the file rows they came from. */
export function OrderCheck({ order, quotation, onRemove, onChanged }: Props) {
  const count = order.findings.length
  return (
    <article aria-label={`Order ${order.reference}`} data-testid="order-check">
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
        <Typography variant="subtitle1" component="h3">
          {order.reference}
        </Typography>
        {count === 0 ? (
          <StatusChip kind="success" label="Matches the quotation" />
        ) : (
          <StatusChip
            kind="warning"
            label={count === 1 ? '1 difference' : `${count} differences`}
          />
        )}
        <QuietButton aria-label={`Remove order ${order.reference}`} onClick={onRemove}>
          Remove
        </QuietButton>
      </Stack>
      <Typography variant="body2" color="textSecondary">
        Placed {order.orderedOn} on {quotation?.vendorName}, {quotation?.reference}
      </Typography>
      {count > 0 && <Findings findings={order.findings} />}
      <DeliverySection order={order} onChanged={onChanged} />
    </article>
  )
}

function Findings({ findings }: { findings: OrderFinding[] }) {
  return (
    <TableContainer sx={{ mt: 2 }}>
      <Table size="small" aria-label="Differences from the quotation">
        <TableHead>
          <TableRow>
            <TableCell>Item</TableCell>
            <TableCell>What differs</TableCell>
            <TableCell align="right">Quoted</TableCell>
            <TableCell align="right">Ordered</TableCell>
            <TableCell align="right">Cost difference before GST</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {findings.map((f) => (
            <TableRow key={`${f.kind}-${f.item}`} data-testid="order-finding">
              <TableCell>{f.item ?? 'Whole order'}</TableCell>
              <TableCell>{FINDING_LABELS[f.kind]}</TableCell>
              <TableCell align="right">
                <Side finding={f} value={f.quoted} row={f.quoteRow} />
              </TableCell>
              <TableCell align="right">
                <Side finding={f} value={f.ordered} row={f.orderRow} />
              </TableCell>
              <TableCell align="right">{signed(f.costDifference)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

interface SideProps {
  finding: OrderFinding
  value: string | null
  row: number | null
}

function Side({ finding, value, row }: SideProps) {
  if (value === null && row === null) return <>—</>
  const oneSided = finding.kind === 'not-quoted' || finding.kind === 'not-ordered'
  return (
    <>
      {value ?? (oneSided ? 'Listed' : 'Not stated')}
      {row !== null && (
        <Typography variant="body2" color="textSecondary">
          file row {row}
        </Typography>
      )}
    </>
  )
}
