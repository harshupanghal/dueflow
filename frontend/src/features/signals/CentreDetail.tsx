import Typography from '@mui/material/Typography'
import { DataTable } from '../../components/DataTable'
import { RowLink } from '../../components/RowLink'
import { StatusChip } from '../../components/StatusChip'
import { HoursControl } from './HoursControl'
import type { Centre, SignalsProps } from './types'

/** One work centre: the hours promised by each date against the hours it works until then. */
export function CentreDetail({
  centre,
  onChanged,
}: { centre: Centre } & Pick<SignalsProps, 'onChanged'>) {
  return (
    <div data-testid="centre-detail">
      <HoursControl centre={centre} onChanged={onChanged} />
      {centre.orders.length > 0 && (
        <>
          <Typography variant="subtitle1" component="h3" sx={{ mt: 6, mb: 1 }}>
            Hours by promised date
          </Typography>
          <DataTable
            label={`Work at ${centre.name}`}
            rows={centre.orders}
            rowKey={(o) => o.salesOrderId}
            rowTestId="centre-order"
            columns={[
              {
                id: 'order',
                header: 'Order',
                cell: (o) => (
                  <RowLink to={`/orders/${o.salesOrderId}`} detail={o.buyerName}>
                    {o.reference}
                  </RowLink>
                ),
              },
              { id: 'due', header: 'Promised by', cell: (o) => <>{o.dueOn}</> },
              {
                id: 'work',
                header: 'All work by then',
                right: true,
                cell: (o) => o.promisedHours,
              },
              {
                id: 'available',
                header: 'Hours there are',
                right: true,
                cell: (o) => o.availableHours ?? 'Not known',
              },
              {
                id: 'short',
                header: 'Short',
                right: true,
                cell: (o) =>
                  o.short && o.short !== '0' ? (
                    <StatusChip kind="danger" label={o.short} />
                  ) : (
                    (o.short ?? 'Not known')
                  ),
              },
            ]}
          />
        </>
      )}
      {centre.undatedHours !== '0' && (
        <Typography variant="body2" color="textSecondary" sx={{ mt: 4 }}>
          {centre.undatedHours} more hours are for orders without a promised date, so they are not
          counted above.
        </Typography>
      )}
    </div>
  )
}
