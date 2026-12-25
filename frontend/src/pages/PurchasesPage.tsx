import Button from '@mui/material/Button'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { PageHeader } from '../components/PageHeader'
import { PageTabs } from '../components/PageTabs'
import { SidePanel } from '../components/SidePanel'
import { NewPurchaseForm } from '../features/procurement/NewPurchaseForm'
import { PurchasesTable } from '../features/procurement/PurchasesTable'
import { VendorsPanel } from '../features/procurement/VendorsPanel'

export default function PurchasesPage() {
  const navigate = useNavigate()
  const [adding, setAdding] = useState(false)
  return (
    <>
      <PageHeader
        title="Procurement"
        description="Compare what suppliers quote, and check your purchase orders against it."
        actions={
          <Button variant="contained" data-testid="purchase-add" onClick={() => setAdding(true)}>
            New purchase
          </Button>
        }
      />
      <PageTabs
        label="Procurement"
        tabs={[
          { id: 'purchases', label: 'Purchases', content: <PurchasesTable /> },
          { id: 'suppliers', label: 'Suppliers', content: <VendorsPanel /> },
        ]}
      />
      <SidePanel open={adding} title="New purchase" onClose={() => setAdding(false)}>
        <NewPurchaseForm onCreated={(id) => navigate(`/procurement/${id}`)} />
      </SidePanel>
    </>
  )
}
