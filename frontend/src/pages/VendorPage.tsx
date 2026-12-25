import { useParams } from 'react-router-dom'
import { DataRegion } from '../components/DataRegion'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { VendorOrders } from '../features/procurement/VendorOrders'
import { VendorPrices } from '../features/procurement/VendorPrices'
import { useVendor } from '../features/procurement/useVendor'
import { BackLink } from '../components/BackLink'

export default function VendorPage() {
  const { vendorId = '' } = useParams()
  const { state, vendor, error, reload } = useVendor(vendorId)
  return (
    <>
      <BackLink to="/procurement">Procurement</BackLink>
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {vendor && (
          <>
            <PageHeader
              title={vendor.name}
              description="What your own quotations, orders and deliveries show. It is not a rating."
            />
            <>
              <Panel>
                <VendorOrders orders={vendor.orders} />
              </Panel>
              <Panel>
                <VendorPrices items={vendor.items} />
              </Panel>
            </>
          </>
        )}
      </DataRegion>
    </>
  )
}
