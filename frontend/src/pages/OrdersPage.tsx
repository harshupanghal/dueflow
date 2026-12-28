import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ConnectedImport } from '../components/ConnectedImport'
import { PageHeader } from '../components/PageHeader'
import { SidePanel } from '../components/SidePanel'
import { NewOrderForm } from '../features/orders/NewOrderForm'
import { OrdersTable } from '../features/orders/OrdersTable'
import { TallyImport } from '../features/orders/TallyImport'
import { ZohoOrders } from '../features/orders/ZohoOrders'

export default function OrdersPage() {
  const navigate = useNavigate()
  const [adding, setAdding] = useState(false)
  const [importing, setImporting] = useState(false)
  const [imports, setImports] = useState(0) // a new one shows the list again
  const added = () => setImports((n) => n + 1)
  return (
    <>
      <PageHeader
        title="Orders"
        description="Which customer orders need attention, and why."
        actions={
          <Stack direction="row" spacing={2} useFlexGap sx={{ flexWrap: 'wrap' }}>
            <ConnectedImport
              kind="zoho"
              title="Import from Zoho Books"
              hint="Nothing is added until you choose the orders."
              testId="zoho-orders"
            >
              {(close) => <ZohoOrders onAdded={added} onClose={close} />}
            </ConnectedImport>
            <Button
              variant="outlined"
              data-testid="tally-import"
              onClick={() => setImporting(true)}
            >
              Import from Tally
            </Button>
            <Button
              variant="contained"
              data-testid="sales-order-add"
              onClick={() => setAdding(true)}
            >
              Add an order
            </Button>
          </Stack>
        }
      />
      <OrdersTable key={imports} />
      <SidePanel open={adding} title="New order" onClose={() => setAdding(false)}>
        <NewOrderForm
          onSaved={(order) => navigate(`/orders/${order.salesOrderId}`)}
          onCancel={() => setAdding(false)}
        />
      </SidePanel>
      <SidePanel
        roomy
        open={importing}
        title="Import from Tally"
        hint="Nothing is added until you choose the orders."
        onClose={() => setImporting(false)}
      >
        <TallyImport onAdded={added} onClose={() => setImporting(false)} />
      </SidePanel>
    </>
  )
}
