import Stack from '@mui/material/Stack'
import { useNavigate } from 'react-router-dom'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { NewPurchaseForm } from '../features/procurement/NewPurchaseForm'
import { PurchasesTable } from '../features/procurement/PurchasesTable'
import { VendorsPanel } from '../features/procurement/VendorsPanel'

export default function PurchasesPage() {
  const navigate = useNavigate()
  return (
    <>
      <PageHeader
        title="Procurement"
        description="Compare what suppliers quote, and check your purchase orders against the quotation."
      />
      <Stack spacing={4}>
        <Panel>
          <NewPurchaseForm onCreated={(id) => navigate(`/procurement/${id}`)} />
        </Panel>
        <Panel>
          <PurchasesTable />
        </Panel>
        <VendorsPanel />
      </Stack>
    </>
  )
}
