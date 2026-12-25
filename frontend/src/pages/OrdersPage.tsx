import Button from '@mui/material/Button'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { PageHeader } from '../components/PageHeader'
import { SidePanel } from '../components/SidePanel'
import { NewOrderForm } from '../features/orders/NewOrderForm'
import { OrdersTable } from '../features/orders/OrdersTable'

export default function OrdersPage() {
  const navigate = useNavigate()
  const [adding, setAdding] = useState(false)
  return (
    <>
      <PageHeader
        title="Orders"
        description="Which customer orders need attention, and why."
        actions={
          <Button variant="contained" data-testid="sales-order-add" onClick={() => setAdding(true)}>
            Add an order
          </Button>
        }
      />
      <OrdersTable />
      <SidePanel open={adding} title="New order" onClose={() => setAdding(false)}>
        <NewOrderForm
          onSaved={(order) => navigate(`/orders/${order.salesOrderId}`)}
          onCancel={() => setAdding(false)}
        />
      </SidePanel>
    </>
  )
}
