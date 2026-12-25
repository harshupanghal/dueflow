import Button from '@mui/material/Button'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { StatusChip } from '../../components/StatusChip'
import { ComparisonTotals } from './ComparisonTotals'
import { ISSUE_LABELS } from './types'
import type { ComparedItem, Purchase, Quotation, QuotedPrice } from './types'

interface Props {
  purchase: Purchase
  onRemove: (quotation: Quotation) => void
}

/** Every item against every supplier. "Lowest" is the backend's: it is given only among valid
 *  quotations for the same unit and quantity, and is a fact about price, not a recommendation. */
export function ComparisonTable({ purchase, onRemove }: Props) {
  const { quotations, items } = purchase
  return (
    <TableContainer>
      <Table
        size="small"
        aria-label="Quotations compared"
        data-testid="comparison-table"
        sx={{ '& td, & th': { verticalAlign: 'top' }, '& tbody th': { minWidth: 180 } }}
      >
        <TableHead>
          <TableRow>
            <TableCell>Item</TableCell>
            {quotations.map((q) => (
              <TableCell key={q.quotationId} align="right" sx={{ minWidth: 170 }}>
                {q.expired && <StatusChip kind="danger" label="Expired" />} {q.vendorName}
                <Typography variant="body2" color="text.secondary">
                  {q.reference}, {q.quotedOn}
                </Typography>
                <Button
                  size="small"
                  aria-label={`Remove the quotation from ${q.vendorName}`}
                  onClick={() => onRemove(q)}
                >
                  Remove
                </Button>
              </TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {items.map((item) => (
            <ItemRow key={item.item} item={item} quotations={quotations} />
          ))}
        </TableBody>
        <ComparisonTotals quotations={quotations} />
      </Table>
    </TableContainer>
  )
}

function ItemRow({ item, quotations }: { item: ComparedItem; quotations: Quotation[] }) {
  return (
    <TableRow data-testid="comparison-item">
      <TableCell component="th" scope="row">
        {item.item}
        {item.description && (
          <Typography variant="body2" color="text.secondary">
            {item.description}
          </Typography>
        )}
        {item.issues.map((issue) => (
          <StatusChip key={issue} kind="warning" label={ISSUE_LABELS[issue]} />
        ))}
      </TableCell>
      {quotations.map((q) => (
        <TableCell key={q.quotationId} align="right">
          <Price price={item.prices.find((p) => p.quotationId === q.quotationId)} />
        </TableCell>
      ))}
    </TableRow>
  )
}

function Price({ price }: { price: QuotedPrice | undefined }) {
  if (!price) return <Typography color="text.secondary">Not quoted</Typography>
  return (
    <>
      <Typography component="div">
        {price.lowest && <StatusChip kind="success" label="Lowest" />} {price.unitPrice}
      </Typography>
      <Typography variant="body2" color="text.secondary">
        {price.quantity} {price.unit ?? '(unit not stated)'} = {price.total}
      </Typography>
      <Typography variant="body2" color="text.secondary" title={price.source}>
        {price.taxRate === null ? 'GST not stated' : `GST ${price.taxRate}%`}, file row{' '}
        {price.fileRow}
      </Typography>
    </>
  )
}
