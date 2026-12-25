import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { count } from '../../components/count'
import { Records } from '../../components/Records'
import { RowLink } from '../../components/RowLink'
import { SidePanel } from '../../components/SidePanel'
import { StatusChip } from '../../components/StatusChip'
import type { Column } from '../../components/useRows'
import { CentreDetail } from './CentreDetail'
import { ImportSection } from './ImportSection'
import type { Centre, SignalsProps } from './types'
import { hoursLine } from './words'

const isShort = (o: Centre['orders'][number]) => Boolean(o.short && o.short !== '0')

/** Each work centre in one line: how much it works and the first promise its hours miss. The
 *  orders behind it open beside the list. */
export function CentresPanel({ signals, onChanged }: SignalsProps) {
  const [name, setName] = useState('')
  const [open, setOpen] = useState(false)
  const opened = signals.centres.find((c) => c.name === name)
  const columns: Column<Centre>[] = [
    {
      id: 'centre',
      header: 'Work centre',
      width: '34%',
      cell: (c) => (
        <RowLink
          testId="centre-open"
          detail={hoursLine(c) ?? 'Nobody has said how many hours it works'}
          onOpen={() => {
            setName(c.name)
            setOpen(true)
          }}
        >
          {c.name}
        </RowLink>
      ),
    },
    { id: 'fits', header: 'Promised dates', cell: (c) => <Fits centre={c} /> },
    {
      id: 'first',
      header: 'First date it misses',
      cell: (c) => {
        const first = c.orders.find(isShort)
        return first && `${first.dueOn}, short ${first.short} hours`
      },
    },
    { id: 'orders', header: 'Orders', right: true, cell: (c) => c.orders.length },
  ]
  return (
    <ImportSection
      kind="work"
      title="Production capacity"
      list="work list"
      dateLabel="Hours left on"
      fileHint="The first row names the columns: order (the buyer’s order number), work centre and hours still to work. Buyer is read when present."
      imported={signals.work}
      onChanged={onChanged}
    >
      {signals.centres.length === 0 ? (
        <Typography data-testid="signals-no-work">
          Import the hours still to work on each order to see whether the promised dates fit.
        </Typography>
      ) : (
        <Records
          label="Work centres"
          rows={signals.centres}
          columns={columns}
          rowKey={(c) => c.name}
          rowTestId="work-centre"
          search={{ hint: 'Work centre', text: (c) => c.name }}
        />
      )}
      <SidePanel roomy open={open} title={name} onClose={() => setOpen(false)}>
        {opened && <CentreDetail centre={opened} onChanged={onChanged} />}
      </SidePanel>
    </ImportSection>
  )
}

function Fits({ centre }: { centre: Centre }) {
  if (!centre.hoursPerDay) return <StatusChip kind="neutral" label="Not judged" />
  const late = centre.orders.filter(isShort).length
  return (
    <Box component="span">
      {late > 0 ? (
        <StatusChip kind="danger" label={`${count(late, 'order')} short of hours`} />
      ) : (
        <StatusChip kind="success" label="Hours fit" />
      )}
    </Box>
  )
}
