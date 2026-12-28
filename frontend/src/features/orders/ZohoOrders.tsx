import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { api } from '../../api/client'
import type { components } from '../../api/schema'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { ErrorLine } from '../../components/Field'
import { PickList } from '../../components/PickList'
import { OrderDrafts } from './OrderDrafts'
import type { TallyDraft } from './types'
import { useOrderDrafts } from './useOrderDrafts'

type Orders = components['schemas']['OutsideOrders']

interface Props {
  onAdded: () => void
  onClose: () => void
}

/** Sales orders in Zoho Books. Choosing some shows their lines; adding them is a second step. */
export function ZohoOrders({ onAdded, onClose }: Props) {
  const { state, data, error, reload } = useResource(
    () => api.get<Orders>('/v1/connections/zoho/orders'),
    [],
  )
  const drafts = useOrderDrafts(onAdded)

  if (drafts.choices)
    return (
      <Stack spacing={4}>
        <Button size="small" sx={{ alignSelf: 'flex-start' }} onClick={drafts.forget}>
          Back to the list
        </Button>
        <ErrorLine message={drafts.error} />
        <OrderDrafts drafts={drafts} onClose={onClose} />
      </Stack>
    )
  return (
    <>
      <ErrorLine message={drafts.error} />
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        <PickList
          label="Sales orders in Zoho Books"
          items={(data?.orders ?? []).map((o) => ({
            id: o.orderId,
            title: `${o.reference || 'No order number'}, ${o.party}`,
            detail: [o.orderedOn && `Ordered ${o.orderedOn}`, o.status].filter(Boolean).join(', '),
          }))}
          more={data?.more ?? false}
          searchHint="Order or customer"
          most={20}
          busy={drafts.busy}
          testId="zoho-order"
          action={(n) => (n ? `Show ${n} with their items` : 'Show the items')}
          onChosen={(orderIds) =>
            void drafts.read(() =>
              api.post<TallyDraft>('/v1/connections/zoho/orders/drafts', { orderIds }),
            )
          }
        />
      </DataRegion>
    </>
  )
}
