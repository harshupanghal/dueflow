import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { ConnectedImport } from '../../components/ConnectedImport'
import { count } from '../../components/count'
import { Records } from '../../components/Records'
import { RowLink } from '../../components/RowLink'
import { SidePanel } from '../../components/SidePanel'
import { StackBar } from '../../components/StackBar'
import type { Column, View } from '../../components/useRows'
import { series } from '../../theme/tokens'
import { ImportSection } from './ImportSection'
import { ItemDetail } from './ItemDetail'
import type { NeededItem, SignalsProps } from './types'
import { itemName } from './words'
import { TallyStock } from './TallyStock'
import { ZohoStock } from './ZohoStock'

const waits = (item: NeededItem, status: string) => item.orders.some((o) => o.status === status)

const VIEWS: View<NeededItem>[] = [
  { id: 'short', label: 'Short', match: (m) => waits(m, 'short') },
  { id: 'coming', label: 'Waiting for supply', match: (m) => waits(m, 'coming') },
  { id: 'not-counted', label: 'Not in the stock count', match: (m) => m.counted === null },
  { id: 'not-linked', label: 'Supply not linked', match: (m) => m.notLinked.length > 0 },
]

/** Every item open orders need, short ones first. A row says how it stands; the orders behind it
 *  open beside the list. */
export function MaterialsPanel({ signals, onChanged }: SignalsProps) {
  const [opened, setOpened] = useState<NeededItem | null>(null)
  const [open, setOpen] = useState(false)
  const columns: Column<NeededItem>[] = [
    {
      id: 'item',
      header: 'Item',
      width: '30%',
      sortBy: (m) => m.item,
      cell: (m) => (
        <RowLink
          testId="item-open"
          detail={m.description}
          onOpen={() => {
            setOpened(m)
            setOpen(true)
          }}
        >
          {itemName(m)}
        </RowLink>
      ),
    },
    {
      id: 'short',
      header: 'Short',
      right: true,
      sortBy: (m) => Number(m.short),
      cell: (m) =>
        waits(m, 'short') ? (
          <Box component="strong" sx={{ color: 'error.main', fontWeight: 600 }}>
            {m.short}
          </Box>
        ) : (
          m.short
        ),
    },
    {
      id: 'cover',
      header: 'How it is covered',
      width: '18%',
      hide: 'phone',
      cell: (m) => <Cover item={m} />,
    },
    {
      id: 'needed',
      header: 'Needed',
      right: true,
      sortBy: (m) => Number(m.needed),
      cell: (m) => m.needed,
    },
    { id: 'hand', header: 'In hand', right: true, cell: (m) => m.inHand },
    { id: 'coming', header: 'Coming', right: true, cell: (m) => m.coming },
    {
      id: 'orders',
      header: 'Orders',
      right: true,
      sortBy: (m) => m.orders.length,
      cell: (m) => {
        const short = m.orders.filter((o) => o.status === 'short').length
        return short > 0 ? `${short} of ${m.orders.length} short` : m.orders.length
      },
    },
  ]
  return (
    <ImportSection
      kind="stock"
      title="Material"
      list="stock count"
      dateLabel="Stock counted on"
      fileHint="A CSV whose first row names the columns: item and quantity (unit, description and location are read when present), or Tally’s Stock Summary, item by item, exported as XML."
      imported={signals.stock}
      onChanged={onChanged}
      otherWay={
        <>
          <ConnectedImport kind="zoho" title="Import from Zoho Books" testId="zoho-stock">
            {() => <ZohoStock onChanged={onChanged} />}
          </ConnectedImport>
          <ConnectedImport kind="tally" title="Use what Tally sent" testId="tally-stock">
            {() => <TallyStock onChanged={onChanged} />}
          </ConnectedImport>
        </>
      }
    >
      {signals.materials.length === 0 ? (
        <Typography data-testid="signals-no-materials">
          No open order has a material list. Import one on each order’s page to see what is short.
        </Typography>
      ) : (
        <>
          <Records
            label="Material needed by open orders"
            rows={signals.materials}
            columns={columns}
            rowKey={(m) => `${m.item} ${m.unit ?? ''}`}
            rowTestId="needed-item"
            search={{ hint: 'Item, order or buyer', text: searchText }}
            views={VIEWS}
          />
          <Typography variant="body2" color="textSecondary" sx={{ mt: 4, maxWidth: '75ch' }}>
            Stock and later deliveries go to the order promised first. This is only how DueFlow
            counts: nothing is reserved.
          </Typography>
        </>
      )}
      <SidePanel
        roomy
        open={open}
        title={opened ? itemName(opened) : ''}
        hint={
          opened &&
          `${opened.description ?? 'Material'}, needed by ${count(opened.orders.length, 'order')}`
        }
        onClose={() => setOpen(false)}
      >
        {opened && <ItemDetail item={opened} />}
      </SidePanel>
    </ImportSection>
  )
}

const searchText = (m: NeededItem) =>
  [m.item, m.description, ...m.orders.flatMap((o) => [o.reference, o.buyerName])].join(' ')

/** What is in hand, on its way and short, as parts of what is needed. */
export function Cover({ item, height }: { item: NeededItem; height?: number }) {
  return (
    <StackBar
      height={height}
      parts={[
        { label: 'In hand', value: item.inHand, color: series.held },
        { label: 'Coming', value: item.coming, color: series.coming },
        { label: 'Short', value: item.short, color: series.short },
      ]}
    />
  )
}
