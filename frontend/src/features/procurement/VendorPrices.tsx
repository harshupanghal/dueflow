import Typography from '@mui/material/Typography'
import { money } from '../../components/money'
import { Records } from '../../components/Records'
import { RowLink } from '../../components/RowLink'
import type { Column } from '../../components/useRows'
import { signed } from './signed'
import type { VendorDetail } from './types'

type Item = VendorDetail['items'][number]
type Price = Item['prices'][number] & { item: string }

const COLUMNS: Column<Price>[] = [
  {
    id: 'item',
    header: 'Item',
    width: '28%',
    sortBy: (p) => p.item,
    cell: (p) => (
      <RowLink to={`/procurement/${p.purchaseId}`} detail={p.reference}>
        {p.item}
      </RowLink>
    ),
  },
  { id: 'day', header: 'Quoted on', sortBy: (p) => p.quotedOn, cell: (p) => p.quotedOn },
  { id: 'quantity', header: 'Quantity', right: true, cell: (p) => `${p.quantity} ${p.unit ?? ''}` },
  {
    id: 'price',
    header: 'Unit price',
    right: true,
    sortBy: (p) => Number(p.unitPrice),
    cell: (p) => <strong>{money(p.unitPrice)}</strong>,
  },
  {
    id: 'change',
    header: 'Change from the one before',
    right: true,
    sortBy: (p) => (p.changePercent === null ? null : Number(p.changePercent)),
    cell: (p) => (p.change === null ? '—' : `${signed(p.change)} (${signed(p.changePercent)}%)`),
  },
]

/** Every price this supplier quoted, newest first per item. The quantity sits beside the price
 *  because a different quantity often explains a different price. */
export function VendorPrices({ items }: { items: Item[] }) {
  const prices = items.flatMap(({ item, prices }) => prices.map((p) => ({ ...p, item })))
  return (
    <section aria-labelledby="vendor-prices-title">
      <Typography id="vendor-prices-title" variant="h6" component="h2" sx={{ mb: 3 }}>
        Quoted prices
      </Typography>
      {prices.length === 0 ? (
        <Typography color="textSecondary">No quotations from this supplier now.</Typography>
      ) : (
        <Records
          label="Quoted prices"
          rows={prices}
          columns={COLUMNS}
          rowKey={(p) => `${p.item}-${p.quotationId}`}
          rowTestId="vendor-price"
          search={{ hint: 'Item or quotation', text: (p) => `${p.item} ${p.reference}` }}
          pageSize={10}
        />
      )}
    </section>
  )
}
