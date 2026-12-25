import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { DataRegion } from '../components/DataRegion'
import { Icon } from '../components/Icon'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { AttentionSection } from '../features/orders/AttentionSection'
import { DispatchesSection } from '../features/orders/DispatchesSection'
import { MaterialsSection } from '../features/orders/MaterialsSection'
import { PlanSection } from '../features/orders/PlanSection'
import { RemoveOrder } from '../features/orders/RemoveOrder'
import { SuppliesSection } from '../features/orders/SuppliesSection'
import { useOrder } from '../features/orders/useOrder'

export default function OrderPage() {
  const { salesOrderId = '' } = useParams()
  const navigate = useNavigate()
  const { state, order, error, reload, setOrder } = useOrder(salesOrderId)
  return (
    <>
      <Button
        component={Link}
        to="/orders"
        size="small"
        startIcon={<Icon name="back" />}
        sx={{ ml: -2, mb: 2 }}
      >
        All orders
      </Button>
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {order && (
          <>
            <PageHeader
              title={`Order ${order.reference}`}
              description={`${order.buyerName}, ordered ${order.orderedOn}`}
              actions={<RemoveOrder order={order} onRemoved={() => navigate('/orders')} />}
            />
            <Stack spacing={4}>
              <Panel>
                <AttentionSection order={order} onChanged={setOrder} />
              </Panel>
              <Panel>
                <PlanSection order={order} onChanged={setOrder} />
              </Panel>
              <Panel>
                <DispatchesSection order={order} onChanged={setOrder} />
              </Panel>
              <Panel>
                <MaterialsSection order={order} onChanged={setOrder} />
              </Panel>
              <Panel>
                <SuppliesSection order={order} onChanged={setOrder} />
              </Panel>
            </Stack>
          </>
        )}
      </DataRegion>
    </>
  )
}
