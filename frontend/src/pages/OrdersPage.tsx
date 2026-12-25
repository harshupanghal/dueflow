import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { NewOrderForm } from '../features/orders/NewOrderForm'
import { OrdersTable } from '../features/orders/OrdersTable'

export default function OrdersPage() {
  const navigate = useNavigate()
  const [adding, setAdding] = useState(false)
  return (
    <>
      <PageHeader
        title="Orders"
        description="Which customer orders need attention, and why. Every reason comes from dates and quantities you recorded."
        actions={
          !adding && (
            <Button
              variant="contained"
              data-testid="sales-order-add"
              onClick={() => setAdding(true)}
            >
              Add an order
            </Button>
          )
        }
      />
      <Stack spacing={4}>
        {adding && (
          <Panel>
            <NewOrderForm
              onSaved={(order) => navigate(`/orders/${order.salesOrderId}`)}
              onCancel={() => setAdding(false)}
            />
          </Panel>
        )}
        <Panel>
          <OrdersTable />
        </Panel>
      </Stack>
    </>
  )
}
