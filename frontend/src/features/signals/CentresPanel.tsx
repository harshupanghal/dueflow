import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { StatusChip } from '../../components/StatusChip'
import { HoursControl } from './HoursControl'
import { ImportSection } from './ImportSection'
import { OrderLink } from './OrderLink'
import type { Centre, SignalsProps } from './types'

/** Each work centre: the hours promised by each date against the hours it works until then. */
export function CentresPanel({ signals, onChanged }: SignalsProps) {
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
        <Stack spacing={6}>
          {signals.centres.map((c) => (
            <CentreBlock key={c.name} centre={c} onChanged={onChanged} />
          ))}
        </Stack>
      )}
    </ImportSection>
  )
}

function CentreBlock({ centre, onChanged }: { centre: Centre } & Pick<SignalsProps, 'onChanged'>) {
  return (
    <div data-testid="work-centre">
      <Typography variant="subtitle1" component="h3">
        {centre.name}
      </Typography>
      <HoursControl centre={centre} onChanged={onChanged} />
      {centre.orders.length > 0 && (
        <TableContainer>
          <Table size="small" aria-label={`Work at ${centre.name}`}>
            <TableHead>
              <TableRow sx={{ '& th': { whiteSpace: 'nowrap' } }}>
                <TableCell>Order</TableCell>
                <TableCell>Promised by</TableCell>
                <TableCell align="right">Hours short</TableCell>
                <TableCell align="right">Its hours</TableCell>
                <TableCell align="right">All work by then</TableCell>
                <TableCell align="right">Hours available</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {centre.orders.map((o) => (
                <TableRow key={o.salesOrderId} data-testid="centre-order">
                  <TableCell sx={{ minWidth: 130 }}>
                    <OrderLink order={o} />
                  </TableCell>
                  <TableCell sx={{ whiteSpace: 'nowrap' }}>{o.dueOn}</TableCell>
                  <TableCell align="right">
                    {o.short && o.short !== '0' ? (
                      <StatusChip kind="danger" label={o.short} />
                    ) : (
                      (o.short ?? 'Not known')
                    )}
                  </TableCell>
                  <TableCell align="right">{o.hours}</TableCell>
                  <TableCell align="right">{o.promisedHours}</TableCell>
                  <TableCell align="right">{o.availableHours ?? 'Not known'}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
      {centre.undatedHours !== '0' && (
        <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
          {centre.undatedHours} more hours are for orders without a promised date, so they are not
          counted above.
        </Typography>
      )}
    </div>
  )
}
