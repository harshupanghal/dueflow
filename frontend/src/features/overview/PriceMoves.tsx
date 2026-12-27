import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { money } from '../../components/money'
import { Records } from '../../components/Records'
import { Detail, RowLink } from '../../components/RowLink'
import { SectionHeader } from '../../components/SectionHeader'
import type { Column, View } from '../../components/useRows'
import type { PriceMove } from './types'

const cheaper = (m: PriceMove) => m.changePercent.startsWith('-')

const VIEWS: View<PriceMove>[] = [
  { id: 'dearer', label: 'Dearer', match: (m) => !cheaper(m) },
  { id: 'cheaper', label: 'Cheaper', match: cheaper },
]

const COLUMNS: Column<PriceMove>[] = [
  {
    id: 'item',
    header: 'Item',
    width: '24%',
    sortBy: (m) => m.item,
    cell: (m) => (
      <RowLink to={`/procurement/${m.last.purchaseId}`} detail={m.unit && `Price per ${m.unit}`}>
        {m.item}
      </RowLink>
    ),
  },
  {
    id: 'change',
    header: 'Change',
    sortBy: (m) => Number(m.changePercent),
    cell: (m) => (
      <Box
        component="span"
        sx={{ fontWeight: 600, color: cheaper(m) ? 'success.main' : 'error.main' }}
      >
        {cheaper(m) ? `${m.changePercent.slice(1)}% cheaper` : `${m.changePercent}% dearer`}
      </Box>
    ),
  },
  { id: 'last', header: 'Last order', cell: (m) => <Bought order={m.last} /> },
  { id: 'before', header: 'Order before', cell: (m) => <Bought order={m.before} /> },
  {
    id: 'effect',
    header: 'On the last order',
    right: true,
    sortBy: (m) => Number(m.extraCost),
    cell: (m) =>
      m.extraCost.startsWith('-')
        ? `${money(m.extraCost.slice(1))} less`
        : `${money(m.extraCost)} more`,
  },
]

/** Items ordered twice at different prices, the last order against the one before it. */
export function PriceMoves({ moves }: { moves: PriceMove[] }) {
  return (
    <section aria-labelledby="prices-title">
      <SectionHeader id="prices-title" title="Purchase prices that moved" />
      {moves.length === 0 ? (
        <Typography color="textSecondary" data-testid="prices-none">
          No order changed the price of an item bought before in the same unit.
        </Typography>
      ) : (
        <Records
          label="Purchase prices that moved"
          rows={moves}
          columns={COLUMNS}
          rowKey={(m) => `${m.item} ${m.unit ?? ''}`}
          rowTestId="price-move"
          search={{
            hint: 'Item or supplier',
            text: (m) => `${m.item} ${m.last.vendorName} ${m.before.vendorName}`,
          }}
          views={VIEWS}
          pageSize={10}
        />
      )}
    </section>
  )
}

function Bought({ order }: { order: PriceMove['last'] }) {
  return (
    <>
      {money(order.unitPrice)}
      <Detail>
        {order.vendorName}
        <br />
        {order.reference},{' '}
        <Box component="span" sx={{ whiteSpace: 'nowrap' }}>
          {order.orderedOn}
        </Box>
      </Detail>
    </>
  )
}
