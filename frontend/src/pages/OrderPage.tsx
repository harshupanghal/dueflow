import Box from '@mui/material/Box'
import { useNavigate, useParams } from 'react-router-dom'
import { DataRegion } from '../components/DataRegion'
import { PageHeader } from '../components/PageHeader'
import { PageTabs } from '../components/PageTabs'
import { AttentionSection } from '../features/orders/AttentionSection'
import { DispatchesSection } from '../features/orders/DispatchesSection'
import { MaterialsSection } from '../features/orders/MaterialsSection'
import { OrderStateChip } from '../features/orders/OrderStateChip'
import { PlanSection } from '../features/orders/PlanSection'
import { RemoveOrder } from '../features/orders/RemoveOrder'
import { SuppliesSection } from '../features/orders/SuppliesSection'
import { useOrder } from '../features/orders/useOrder'
import { BackLink } from '../components/BackLink'

export default function OrderPage() {
  const { salesOrderId = '' } = useParams()
  const navigate = useNavigate()
  const { state, order, error, reload, setOrder } = useOrder(salesOrderId)
  const part = order && { order, onChanged: setOrder }
  return (
    <>
      <BackLink to="/orders">All orders</BackLink>
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {order && part && (
          <>
            <PageHeader
              title={`Order ${order.reference}`}
              status={<OrderStateChip state={order.state} />}
              description={`${order.buyerName}, ordered ${order.orderedOn}`}
              actions={<RemoveOrder order={order} onRemoved={() => navigate('/orders')} />}
            />
            <AttentionSection {...part} />
            <Box sx={{ mt: 12 }}>
              <PageTabs
                label="Parts of the order"
                tabs={[
                  {
                    id: 'items',
                    label: 'Items and dispatches',
                    content: <DispatchesSection {...part} />,
                  },
                  { id: 'dates', label: 'Dates', content: <PlanSection {...part} /> },
                  { id: 'material', label: 'Material', content: <MaterialsSection {...part} /> },
                  {
                    id: 'suppliers',
                    label: 'Supplier orders',
                    content: <SuppliesSection {...part} />,
                  },
                ]}
              />
            </Box>
          </>
        )}
      </DataRegion>
    </>
  )
}
