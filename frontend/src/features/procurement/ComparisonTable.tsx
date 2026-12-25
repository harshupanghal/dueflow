import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { money } from '../../components/money'
import { QuietButton } from '../../components/QuietButton'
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
        sx={{
          '& td, & th': { verticalAlign: 'top' },
          '& tbody th': { minWidth: 180 },
          // The item stays in view while the suppliers scroll past it.
          '& :is(thead, tbody, tfoot) tr > :first-of-type': {
            position: 'sticky',
            left: 0,
            zIndex: 1,
            bgcolor: 'background.paper',
          },
        }}
      >
        <TableHead>
          <TableRow>
            <TableCell>Item</TableCell>
            {quotations.map((q) => (
              <TableCell key={q.quotationId} align="right" sx={{ minWidth: 170 }}>
                {q.expired && <StatusChip kind="danger" label="Expired" />} {q.vendorName}
                <Typography variant="body2" color="textSecondary">
                  {q.reference}, {q.quotedOn}
                </Typography>
                <QuietButton
                  aria-label={`Remove the quotation from ${q.vendorName}`}
                  onClick={() => onRemove(q)}
                >
                  Remove
                </QuietButton>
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
          <Typography variant="body2" color="textSecondary">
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
  if (!price) return <Typography color="textSecondary">Not quoted</Typography>
  return (
    <>
      <Typography component="div">
        {price.lowest && <StatusChip kind="success" label="Lowest" />} {money(price.unitPrice)}
      </Typography>
      <Typography
        variant="body2"
        color="textSecondary"
        title={`File row ${price.fileRow}: ${price.source}`}
      >
        {price.quantity} {price.unit ?? '(unit not stated)'} = {money(price.total)},{' '}
        {price.taxRate === null ? 'GST not stated' : `GST ${price.taxRate}%`}
      </Typography>
    </>
  )
}
